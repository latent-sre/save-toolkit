#!/usr/bin/env python3
"""Convert a human-supplied Confluence page export into a DRAFT runbook.

Mechanical assistance for the import flow in ../references/confluence-import.md — a HUMAN (or the
software-engineer agent) runs this on an exported page; scribe then edits the draft into a reviewable runbook.
The script never fetches anything: its input is a file the human already exported. The REST v2
page JSON (`?body-format=view`) converts best, because it carries the title, version, and modified
date beside the body; view/export HTML is next; storage-format XHTML is handled best-effort, with
its macro elements counted as losses rather than mangled.

The draft retains source sections, links and image references, marks commands unverified, and
reports unsupported content and uncopied attachments. It never fetches linked resources or turns
an import into verification. Covered by scripts/test_confluence_import.py.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlsplit

# Template slot order mirrors assets/runbook-template.md; headings must match it byte-for-byte so
# a converted draft diffs cleanly against a hand-copied template.
SLOTS = (
    "Purpose & scope",
    "Trigger",
    "Prerequisites",
    "Triage / first checks",
    "Procedure",
    "Verification",
    "Rollback / cleanup",
    "Escalation",
    "Communication",
)

# Source-heading keywords → template slot. Each keyword must start a word in the lowercased heading
# ("fix" matches "Fix it", never "prefix"); first hit wins in this order. Escalation and
# Communication come first because their headings often carry procedure or alert words ("Escalation
# process", "Alert contacts"). Deliberately narrow: a wrong guess buries content in the wrong slot,
# while headings without a matching ancestor can stay visibly unmapped.
SLOT_KEYWORDS: tuple[tuple[str | None, tuple[str, ...]], ...] = (
    ("Escalation", ("escalat", "on-call", "on call", "paging", "contact", "support")),
    ("Communication", ("communicat", "notif", "stakeholder", "comms")),
    ("Trigger", ("when to use", "trigger", "symptom", "alert")),
    ("Prerequisites", ("before you start", "prerequisite", "requirement", "access", "tooling", "tools")),
    ("Triage / first checks", ("triage", "first check", "diagnos", "impact")),
    ("Rollback / cleanup", ("rollback", "roll back", "revert", "undo", "backout", "back out", "cleanup")),
    ("Verification", ("verif", "validat", "confirm")),
    ("Procedure", ("procedure", "resolution", "remediat", "process", "fix")),
    (None, ("step", "instruction")),  # Generic actions belong to the enclosing section.
    ("Purpose & scope", ("purpose", "overview", "scope", "about", "goal", "summary")),
    ("References", ("reference", "related", "see also", "links")),
)
_SLOT_PATTERNS = tuple(
    (slot, re.compile("|".join(r"\b" + re.escape(keyword) for keyword in keywords)))
    for slot, keywords in SLOT_KEYWORDS
)

UNVERIFIED_MARK = "*Imported command — [unverified] until rehearsed on the target.*"
SERVICE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "runbook-template.md"


@dataclass
class _List:
    ordered: bool
    start: int | None
    step: int
    items: list[tuple[int | None, list[tuple[str, str]]]] = field(default_factory=list)

    def render(self) -> str:
        number = self.start if self.start is not None else (len(self.items) if self.step < 0 else 1)
        numbers = []
        for override, _ in self.items:
            number = override if override is not None else number
            numbers.append(number)
            number += self.step
        # Markdown renumbers reversed/discontinuous lists. Literal labels retain their meaning.
        literal = self.ordered and any(n != numbers[0] + i or not 0 <= n < 10**9
                                       for i, n in enumerate(numbers))
        output = []
        for number, (_, blocks) in zip(numbers, self.items, strict=True):
            marker = f"- **{number}.** " if literal else (f"{number}. " if self.ordered else "- ")
            indent = " " * (2 if literal else len(marker))
            lines = "\n".join(render_blocks(blocks)).rstrip("\n").split("\n")
            output.append(marker + lines[0])
            output.extend(indent + line if line else "" for line in lines[1:])
            output.append("")
        return "\n".join(output).rstrip("\n")


# Elements whose boundaries separate words even though they do not end a block here.
_WORD_BREAKS = {"td", "th", "div", "dt", "dd", "blockquote", "section", "article", "caption"}


def _delimiter(value: str, minimum: int) -> str:
    longest = max((len(match[0]) for match in re.finditer(r"`+", value)), default=0)
    return "`" * max(minimum, longest + 1)


def _inline_code(value: str) -> str:
    """Keep inline literals on one line with unambiguous Markdown delimiters."""
    value = " ".join(value.splitlines())
    if not value:
        return ""
    fence = _delimiter(value, 1)
    pad = " " if value.startswith("`") or value.endswith("`") else ""
    return f"{fence}{pad}{value}{pad}{fence}"


def _history_value(value: str | None) -> str:
    if not value:
        return "<fill in — page history>"
    # Leave ordinary version numbers and timestamps readable in the Markdown source.
    return value if re.fullmatch(r"[0-9][0-9TtZz:.+-]*", value) else _inline_code(value)


def _escape_label(text: str) -> str:
    return re.sub(r"([\\`*_\[\]{}()#+.!|<>~-])", r"\\\1", text)


def _reference(label: str, destination: str = "") -> str:
    """A Markdown link whose label is literal text, or the escaped label alone without a destination."""
    label = _escape_label(" ".join(label.split()))
    return f"[{label}](<{destination}>)" if destination else label


def _integer(value: str | None) -> int | None:
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


@dataclass
class _Section:
    level: int
    heading: str
    rendered_heading: str = ""
    blocks: list[tuple[str, str]] = field(default_factory=list)


class _Extractor(HTMLParser):
    """Collect source sections with their HTML heading levels.

    Blocks are ("text", str) paragraphs/list items or ("code", str) literal blocks. Content inside
    Confluence namespace elements (<ac:...>/<ri:...>) or unsupported media is suppressed and counted:
    a macro's innards are parameters, not prose, and half-copied parameters masquerading as
    instructions are worse than a reported loss. Unclosed suppressed tags can leave suppression
    active; the failure direction is suppressing too much into the loss count, never inventing content.
    """

    # Recognize images in exported titles so they can be counted without polluting the title.
    RCDATA_CONTENT_ELEMENTS = ("textarea",)  # type: ignore[misc]

    def __init__(self, title: str | None = None) -> None:
        super().__init__(convert_charrefs=True)
        # A title supplied from outside the body (--title or the page JSON) is final: every body h1
        # then stays a section, except one that repeats the title.
        self.title = title or ""
        self._title_fixed = bool(title)
        self.title_source = "supplied" if title else None
        self.sections = [_Section(0, "")]
        self.macro_count = 0
        self.image_count = 0
        self.media_count = 0
        self.table_count = 0
        self.unusable_destinations = 0
        self._ac_depth = 0
        self._media: list[str] = []
        self._in_title = False
        self._heading: str | None = None
        self._pre: list[str] | None = None
        self._interrupted_pre = False
        self._inline: list[str] | None = None
        self._text: list[str] = []
        self._lists: list[_List] = []
        self._link: tuple[int, str] | None = None
        self._linked_images: list[str] = []
        self._in_cell = False
        self._row_cells = 0

    def _destination(self, value: str | None) -> str:
        value = (value or "").strip()
        try:
            valid = bool(value) and not any(ord(c) < 32 for c in value)
            valid = valid and urlsplit(value).scheme.lower() in {"", "http", "https", "mailto"}
        except ValueError:
            valid = False
        if not valid:
            self.unusable_destinations += 1
            return ""
        return quote(value, safe="/:#?&=%@+;,-._~")

    def _finish_link(self) -> None:
        if self._link is not None:
            start, destination = self._link
            label = "".join(self._text[start:]).strip() or destination
            self._text[start:] = [_reference(label, destination), *self._linked_images]
            self._linked_images.clear()
            self._link = None

    def _finish_inline(self) -> None:
        if self._inline is not None:
            self._text.append(_inline_code("".join(self._inline)))
            self._inline = None

    def _flush_text(self) -> None:
        self._finish_inline()
        self._finish_link()
        # Inline fragments keep the spacing the source gave them: "<b>APP</b>-blue" is one word.
        text = re.sub(r" {2,}", " ", "".join(self._text)).strip()
        self._text = []
        if text:
            self._append_block("text", text)

    def _append_block(self, kind: str, text: str) -> None:
        blocks = (self._lists[-1].items[-1][1] if self._lists and self._lists[-1].items
                  else self.sections[-1].blocks)
        blocks.append((kind, text))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._in_title:
            if tag == "img":
                self.image_count += 1
            return
        if tag in {"iframe", "object", "embed", "video", "audio", "svg", "script", "style"} and not self._ac_depth:
            self.media_count += 1
            if tag != "embed":  # Void media has no descendants to suppress.
                self._media.append(tag)
            return
        if self._media:
            return
        if ":" in tag:  # ac:/ri: namespace — Confluence macro machinery, not content
            if self._ac_depth == 0:
                self.macro_count += 1
            self._ac_depth += 1
            return
        if self._ac_depth:
            return
        attributes = dict(attrs)
        if tag == "a" and self._pre is None:
            self._finish_inline()
            self._finish_link()
            if "href" in attributes:
                self._link = (len(self._text), self._destination(attributes["href"]))
        elif tag == "img":
            self._image(attributes)
        elif tag == "title":
            self._in_title = True
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._flush_text()
            self._heading = ""
        elif tag == "pre":
            self._flush_text()
            self._pre = []
            self._interrupted_pre = False
        elif tag == "br" and self._heading is not None:
            self.handle_data(" ")
        elif tag == "br" and self._pre is not None:
            self._pre.append("\n")
        elif tag == "table":
            self.table_count += 1
        elif tag in {"ul", "ol"}:
            self._flush_text()
            self._lists.append(_List(tag == "ol", _integer(attributes.get("start")),
                                     -1 if "reversed" in attributes else 1))
        elif tag == "li":
            self._flush_text()
            if self._lists:
                self._lists[-1].items.append((_integer(attributes.get("value")), []))
        elif tag in {"td", "th"}:
            self._text.append(" | " if self._row_cells else " ")
            self._row_cells += 1
            self._in_cell = True
        elif tag in {"p", "tr", "br"}:
            if tag == "tr":
                self._row_cells = 0
            # A row stays one line: paragraphs and breaks inside a cell only separate words.
            if tag != "tr" and (self._in_cell or (tag == "br" and self._link is not None)):
                self._text.append(" ")
            else:
                self._flush_text()
        elif tag in _WORD_BREAKS:
            self._text.append(" ")
        elif tag in {"code", "tt"} and self._pre is None and self._heading is None and self._link is None:
            self._inline = []

    def _pre_fragment(self, text: str) -> None:
        # Keep line boundaries without presenting fragments as runnable commands.
        if text.strip():
            self._append_block("text", "  \n".join(_inline_code(line) for line in text.splitlines()))

    def _image(self, attributes: dict[str, str | None]) -> None:
        self.image_count += 1
        self._finish_inline()
        label = attributes.get("alt") or "image"
        destination = self._destination(attributes.get("src"))
        if self._pre is not None:
            if not self._interrupted_pre:
                self._append_block("text", "*[unverified] Image interrupts this block. Check the original before use.*")
            self._interrupted_pre = True
            self._pre_fragment("".join(self._pre))
            self._pre.clear()
            self._append_block("text", "Image: " + _reference(label, destination))
        elif self._link is not None:
            # Render the enclosing link and the image reference as adjacent links.
            self._text.append(f" {label} ")
            if destination:
                self._linked_images.append(" " + _reference("image", destination))
        else:
            self._text.append(" Image: " + _reference(label, destination) + " ")

    def handle_endtag(self, tag: str) -> None:
        if self._in_title:
            if tag == "title":
                self._in_title = False
                if not self._title_fixed:
                    self.title = " ".join(self.title.split())
                    self.title_source = "title element" if self.title else None
            return
        if self._media:
            if tag == self._media[-1]:
                self._media.pop()
            return
        if ":" in tag:
            self._ac_depth = max(0, self._ac_depth - 1)
            return
        if self._ac_depth:
            return
        if tag == "a":
            self._finish_link()
        if tag in _WORD_BREAKS:
            self._text.append(" ")
        elif tag in {"code", "tt"}:
            self._finish_inline()
        if tag in {"td", "th", "tr", "table"}:
            self._in_cell = False
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._finish_link()
            rendered = " ".join("".join(self._text).split())
            self._text = []
            heading = " ".join((self._heading or "").split())
            self._heading = None
            if tag == "h1" and heading and not self.title:
                self.title = heading
                self.title_source = "first heading"
            if heading or rendered:
                # A page-title h1 starts a fresh outline. Its own prose is introductory.
                label = "" if tag == "h1" and heading == " ".join(self.title.split()) else heading
                section = _Section(int(tag[1]), label, rendered)
                if not label and rendered != _reference(heading):
                    # Keep title links in the intro without putting Markdown in the title or slug.
                    section.blocks.append(("text", rendered))
                self.sections.append(section)
        elif tag == "pre" and self._pre is not None:
            code = "".join(self._pre).strip("\n")
            self._pre = None
            if self._interrupted_pre:
                self._pre_fragment(code)
            elif code.strip():
                self._append_block("code", code)
        elif tag in {"ul", "ol"} and self._lists:
            self._flush_text()
            self._append_block("text", self._lists.pop().render())
        elif tag in {"li", "tr"} or (tag == "p" and not self._in_cell):
            self._flush_text()

    def handle_data(self, data: str) -> None:
        if self._ac_depth or self._media:
            return
        if self._in_title:
            if not self._title_fixed:
                self.title += data
                self.title_source = "title element" if self.title.strip() else None
        elif self._heading is not None:
            # Route on plain text alone. Link destinations belong only in the rendered draft.
            self._heading += data
            self._text.append(data if self._link is not None else _escape_label(data))
        elif self._pre is not None:
            self._pre.append(data)
        elif self._inline is not None:
            self._inline.append(data)
        elif data:
            if self._link is None:
                data = re.sub(r"(?<!\\)[<>]", r"\\\g<0>", data)
            self._text.append(re.sub(r"\s+", " ", data))

    def close(self) -> None:
        self._flush_text()
        while self._lists:
            self._append_block("text", self._lists.pop().render())
        super().close()


def slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug or "imported-runbook"


def parse_service_id(value: str) -> str:
    """Accept only the template's stable slug shape (assets/runbook-template.md)."""
    if not SERVICE_ID_RE.fullmatch(value):
        raise argparse.ArgumentTypeError(
            "service-id must match ^[a-z0-9][a-z0-9-]*$"
        )
    return value


def parse_owner(value: str) -> str:
    """Reject owner values that cannot satisfy the frontmatter schema."""
    if not value.strip():
        raise argparse.ArgumentTypeError(
            "owner must contain at least one non-whitespace character"
        )
    return value


def map_slot(heading: str, parent_slot: str | None = None) -> str | None:
    lowered = heading.lower()
    if re.match(r"step\s+#?\d+\b", lowered):
        return parent_slot or "Procedure"
    for slot, pattern in _SLOT_PATTERNS:
        if pattern.search(lowered):
            return slot or parent_slot or "Procedure"
    return parent_slot


@dataclass
class _Page:
    html: str
    title: str | None = None
    version: str | None = None
    modified: str | None = None


def read_page(source: Path) -> _Page:
    """Read an export. A page JSON supplies its title, version, and modified date: Cloud REST v2
    `?body-format=view` (`version.createdAt`), or Data Center v1 `?expand=body.view,version`
    (`version.when`)."""
    text = source.read_text(encoding="utf-8", errors="replace")
    if source.suffix.lower() != ".json":
        return _Page(text)
    try:
        page = json.loads(text)
        body = page["body"]["view"]["value"]
    except (ValueError, KeyError, TypeError):
        raise ValueError(
            f"{source}: not a Confluence page JSON with body.view.value; export with ?body-format=view"
        ) from None
    if not isinstance(body, str) or not body.strip():
        raise ValueError(f"{source}: body.view.value is empty")
    version = page.get("version") if isinstance(page.get("version"), dict) else {}
    title = page.get("title")
    modified = version.get("createdAt") or version.get("when")
    return _Page(
        body,
        title.strip() if isinstance(title, str) and title.strip() else None,
        str(version["number"]) if "number" in version else None,
        str(modified) if modified else None,
    )


def render_blocks(blocks: list[tuple[str, str]]) -> list[str]:
    lines: list[str] = []
    for kind, value in blocks:
        if kind == "code":
            fence = _delimiter(value, 3)
            lines += [fence, value, fence, UNVERIFIED_MARK, ""]
        else:
            lines += [value, ""]
    return lines


def _map_sections(sections: list[_Section]) -> tuple[dict[str, list[str]], list[str], list[str]]:
    """Place each source section in its template slot, or keep it under its own heading.

    Returns mapped lines by slot, unmapped lines, and the placement report with warnings.
    """
    mapped: dict[str, list[str]] = {}
    unmapped: list[str] = []
    placements: list[str] = []
    ancestors: list[tuple[_Section, str | None]] = []
    for index, section in enumerate(sections):
        while ancestors and ancestors[-1][0].level >= section.level:
            ancestors.pop()
        heading = section.heading
        if heading:
            slot = map_slot(heading, ancestors[-1][1] if ancestors else None)
            ancestors.append((section, slot))
        else:
            slot = "Purpose & scope"
        if not section.blocks:
            # Parent headings appear in their children's paths. A leaf can be a step on its own.
            has_children = index + 1 < len(sections) and sections[index + 1].level > section.level
            if not heading or has_children:
                continue
        source = " → ".join(f"“{part.heading}”" for part, _ in ancestors) or "“(intro)”"
        path = [part.rendered_heading for part, _ in ancestors]
        if section.blocks:
            body = render_blocks(section.blocks)
        else:
            placements.append(f"  warning: {source} has no body")
            body = ["*[unverified] Source heading only.*", ""]
        if slot:
            if heading:
                rendered = " → ".join(f"“{name}”" for name in path)
                note = f"*(from source section: {rendered})*" if section.blocks else f"**{rendered}**"
                body = [note, "", *body]
            mapped.setdefault(slot, []).extend(body)
            placements.append(f"  mapped   {source} -> {slot}")
        else:
            unmapped += [f"### {' → '.join(path)}", "", *body]
            placements.append(f"  unmapped {source} -> Imported content (unmapped)")
    return mapped, unmapped, placements


def _losses(parser: _Extractor) -> list[str]:
    return [
        f"Confluence macros dropped (not convertible): {parser.macro_count}",
        f"Image attachments not copied: {parser.image_count} (references retained where usable)",
        f"Unsupported media dropped: {parser.media_count}",
        f"HTML tables flattened: {parser.table_count}",
        f"Unusable link or image destinations: {parser.unusable_destinations}",
    ]


def _template_section(heading: str, template_text: str | None = None) -> str:
    """One template section, so a draft carries its safety text unchanged or is not written."""
    try:
        text = TEMPLATE.read_text(encoding="utf-8") if template_text is None else template_text
        return text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0].strip("\n")
    except (OSError, IndexError) as exc:
        raise ValueError(f"cannot read the “{heading}” section of the runbook template {TEMPLATE}") from exc


def _render_draft(title: str, service_id: str, owner: str, mapped: dict[str, list[str]],
                  unmapped: list[str], provenance: list[str]) -> str:
    try:
        template_text = TEMPLATE.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"cannot read the “Procedure” section of the runbook template {TEMPLATE}") from exc
    banner = [line for line in _template_section("Procedure", template_text).splitlines() if line.startswith(">")]
    lines = [
        "---",
        "schema_version: 1",
        f"runbook_id: {slugify(title)}",
        f"service_id: {json.dumps(service_id, ensure_ascii=False)}",
        "status: draft",
        "alert_names: []",
        f"owner: {json.dumps(owner, ensure_ascii=False)}",
        "severity: <P1|P2|P3|P4 / page | ticket>",
        "source_revision: <repository@short-commit or reviewed release identifier>",
        "last_reviewed: null",
        "last_verified: null",
        "verification_evidence: []",
        "version: 1",
        "---",
        "",
        f"# Runbook: {_reference(title)}",
        "",
        "> **Imported draft.** Converted from a Confluence export; every command below is",
        "> `[unverified]` until rehearsed on the target. Fill applicable slots from evidence; mark",
        "> only genuinely inapplicable ones “n/a — why”. Missing applicable evidence stays",
        "> `[unverified]` with an owner and next check. See operational-docs' Confluence-import",
        "> reference for the provenance rules this draft follows.",
        "",
    ]
    for slot in SLOTS:
        lines += [f"## {slot}", ""]
        if slot == "Procedure":
            lines += [*banner, ""]
        lines += mapped.get(slot) or ["<fill in — not present in the source page>", ""]
    lines += [
        "## Post-Incident",
        "",
        *_template_section("Post-Incident", template_text).splitlines(),
        "",
        "## Incident history (living-runbook accretion)",
        "",
        "| Date (UTC) | Incident / drill ref | Version used | Steps that held | Steps that failed / were missing | Follow-up (disposition / PR or evidence reference) |",
        "|---|---|---|---|---|---|",
        "",
        "## Imported content (unmapped)",
        "",
    ]
    lines += unmapped if unmapped else ["(nothing — every source section mapped to a slot)", ""]
    lines += ["## References", ""]
    if "References" in mapped:
        lines += mapped["References"]
    return "\n".join(lines + provenance)


def convert(source: Path, source_url: str | None, service_id: str, owner: str,
            title: str | None = None, *, today: datetime.date | None = None) -> tuple[str, str]:
    """Return (draft_markdown, stdout_report). Raises ValueError on an unusable page JSON.

    `today` dates the provenance's conversion line; it defaults to the local date.
    """
    page = read_page(source)
    parser = _Extractor(title or page.title)
    parser.feed(page.html)
    parser.close()

    title = " ".join((parser.title or source.stem).split())
    mapped, unmapped, placements = _map_sections(parser.sections)
    losses = _losses(parser)

    report = [f"Converted: {source.name} — “{title}”"]
    if parser.title_source is None:
        report.append(f"  warning: no page title found; runbook_id comes from the file name "
                      f"“{source.stem}” — pass --title, or convert the page JSON")
    elif parser.title_source == "first heading":
        report.append("  warning: title taken from the first heading; if that heading is a section, "
                      "pass --title so it stays in the draft")
    report += placements
    report += [f"  losses: {loss}" for loss in losses]

    provenance = [
        "**Import provenance**",
        "",
        f"- Source file: {_inline_code(source.name)}",
        f"- Source page title: “{_reference(title)}”",
    ]
    if source_url:
        provenance.append(f"- Source page URL: {_inline_code(source_url)}")
    provenance += [
        f"- Source page version: {_history_value(page.version)}",
        f"- Source page last modified: {_history_value(page.modified)}",
        f"- Converted: {(today or datetime.date.today()).isoformat()}",
        *(f"- Conversion losses: {loss}" for loss in losses),
        "",
    ]
    return _render_draft(title, service_id, owner, mapped, unmapped, provenance), "\n".join(report)


def main(argv: list[str] | None = None) -> int:
    # The report echoes source headings; captured stdout (an agent's Bash, CI, `> log`) may default
    # to a legacy code page that cannot encode them, and the draft is already written by then.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path,
                        help="exported Confluence page: REST v2 page JSON (preferred) or view/export HTML")
    parser.add_argument("-o", "--output", type=Path, required=True, help="draft runbook path to write")
    parser.add_argument("--source-url", default=None, help="original page URL for provenance")
    parser.add_argument("--service-id", required=True, type=parse_service_id)
    parser.add_argument("--owner", default="<team/role>", type=parse_owner)
    parser.add_argument("--title", default=None,
                        help="page title, when the export is a bare body fragment without one")
    args = parser.parse_args(argv)

    if not args.source.is_file():
        print(f"error: cannot read {args.source}", file=sys.stderr)
        return 1
    try:
        draft, report = convert(args.source, args.source_url, args.service_id, args.owner,
                                args.title.strip() if args.title and args.title.strip() else None)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    try:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        try:
            output = args.output.open("x", encoding="utf-8")
        except FileExistsError:
            print(f"error: {args.output} exists; its history rows are evidence — "
                  "convert to a new path and merge by hand instead", file=sys.stderr)
            return 1
        with output:
            output.write(draft)
    except OSError as exc:
        print(f"error: cannot write {args.output}: {exc}", file=sys.stderr)
        return 1
    print(report)
    print(f"Draft written: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
