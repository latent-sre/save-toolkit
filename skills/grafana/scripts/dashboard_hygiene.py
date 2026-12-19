#!/usr/bin/env python3
"""Dashboard hygiene checker — the mechanically checkable subset of this skill's panel rules.

Offline and standard-library-only. Inspects PromQL text with bounded tokenization and heuristics
without substituting Grafana variables; values are never guessed. No findings means no implemented
rule fired, not that the dashboard is correct. PromQL checks run only for a model reference whose
type is `prometheus`; other or untyped references need their dialect's query validation. Findings
need human review: fixed UIDs can be intentional in provisioned dashboards, and a `_total` suffix
is not type evidence. Prefer dashboard-linter (v0.5.2+ reads V2) where installed for real
query/schema validation; this helper is the portable fallback.

Accepted dashboard models
  * Classic / V1 `spec`  — the `panels[]` + `templating.list[]` shape
  * an app-platform wrapper — `{apiVersion, kind, metadata, spec}`; the `spec` is unwrapped
  * a legacy GET or full `grafana_read.py dashboard` response, including a nested V2 resource
  * V2 (`elements`/`layout`, v2beta1/v2 query shape) — mapped onto the Classic panel shape first;
    every rule applies, and an unknown layout or element kind is refused rather than half-checked.

Exit codes: 0 no review-required findings (advisories may remain), 1 review required,
2 the input could not be checked. Findings are heuristics, not proven defects.
Use --format json for one ASCII-escaped JSON report on stdout, including input errors.
The report's ok means checked, not finding-free; coverage is static_hygiene_only.
--quiet affects text only: JSON always includes every finding. CLI usage errors remain argparse text.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any, NamedTuple, Protocol, cast


class _GrafanaReader(Protocol):
    SafeError: type[Exception]

    def v2_panel_view(self, spec: dict[str, Any], *, uid: str | None = None, version: Any = None) -> dict[str, Any]: ...


_reader_cache: _GrafanaReader | None = None


def _load_reader() -> _GrafanaReader:
    global _reader_cache
    if _reader_cache is not None:
        return _reader_cache
    path = Path(__file__).resolve().with_name("grafana_read.py")
    spec = importlib.util.spec_from_file_location("_dashboard_hygiene_grafana_read", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    _reader_cache = cast(_GrafanaReader, module)
    return _reader_cache


def __getattr__(name: str) -> Any:
    if name == "reader":
        return _load_reader()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

MAX_TEXT = 16000
MAX_DEPTH, MAX_TOKENS = 64, 256
VARIABLE = re.compile(
    r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::[^}]*)?\}|\$([A-Za-z_][A-Za-z0-9_]*)|\[\[([A-Za-z_][A-Za-z0-9_]*)(?::[^]]*)?\]\]"
)
TOKEN = re.compile(
    r'''(?P<string>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`[^`]*`)|(?P<comment>\#[^\n]*)|[A-Za-z0-9_:]+|[^\s]''',
    re.DOTALL,
)

# Panel types for which a unit is meaningful. A `text` or `row` panel has no unit, and flagging one
# would train people to ignore the checker.
UNIT_BEARING = frozenset({"timeseries", "stat", "gauge", "bargauge", "table", "barchart", "trend"})
# Panels that render without querying. Demanding a target or a "no value" string from these reports
# the very documentation panel this skill tells you to add, which trains people to ignore the
# checker as surely as a false unit warning would.
NON_QUERYING = frozenset({"text", "dashlist", "news", "welcome", "alertlist"})
# Range-vector functions whose window must adapt to the panel's resolution.
RATE_FUNCS = re.compile(r"\b(rate|irate|increase)\s*\(")
LABEL_CONTEXT = re.compile(r"\{[^{}]*\}|\b(?:by|without|on|ignoring|group_left|group_right)\s*\([^()]*\)")
RANGE_SELECTOR = re.compile(r"\[([^\]]*)\]")
# A datasource reference that is a literal uid rather than a variable.
BUILTIN_DS = frozenset({"-- Grafana --", "-- Mixed --", "-- Dashboard --", "grafana"})
ADVISORY_RULES = frozenset({
    "panel-title", "panel-description", "panel-units", "panel-no-value",
    "panel-datasource", "dashboard-tags", "template-all-value", "panel-library-unresolved", "target-datasource-unknown",
})


class InputShapeError(ValueError):
    """The checker cannot traverse this input; it has not assessed its hygiene."""


class Finding(NamedTuple):
    """One heuristic finding; preserve three-field unpacking for existing callers."""

    rule: str
    where: str
    detail: str

    @property
    def severity(self) -> str:
        return "advisory" if self.rule in ADVISORY_RULES else "review"

    def as_report(self) -> dict[str, str]:
        return {**self._asdict(), "severity": self.severity}


_SHAPE_NAMES: dict[type[Any], str] = {dict: "an object", list: "an array", str: "a string"}


def require_shape(value: Any, expected: type[Any], where: str, *, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if not isinstance(value, expected):
        raise InputShapeError(f"{where} must be {_SHAPE_NAMES[expected]}")


def walk_panels(items: Any, where: str, *, include_rows: bool = False) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield (location, panel) in tree order, including rows only for dashboard-wide ID checks.

    Validate each container, panel and type here so all checks traverse the same tree.
    """
    require_shape(items, list, where, nullable=True)
    for index, panel in enumerate(items or []):
        location = f"{where}[{index}]"
        require_shape(panel, dict, location)
        require_shape(panel.get("type"), str, f"{location}.type", nullable=True)
        is_row = panel.get("type") == "row"
        if include_rows or not is_row:
            yield location, panel
        if is_row:
            yield from walk_panels(panel.get("panels"), f"{location}.panels", include_rows=include_rows)


def validate_shape(spec: dict[str, Any], root_path: str = "$") -> list[dict[str, Any]]:
    """Validate traversed shapes and return their non-row panels in traversal order.

    Optional null containers retain their existing empty interpretation. Datasource type guards
    and opaque plugin query/config values keep their existing behavior.
    """
    panels: list[dict[str, Any]] = []
    for location, panel in walk_panels(spec.get("panels"), f"{root_path}.panels"):
        panels.append(panel)
        for key in ("title", "description"):
            require_shape(panel.get(key), str, f"{location}.{key}", nullable=True)
        fields = panel.get("fieldConfig")
        require_shape(fields, dict, f"{location}.fieldConfig", nullable=True)
        require_shape((fields or {}).get("defaults"), dict, f"{location}.fieldConfig.defaults", nullable=True)
        targets = panel.get("targets")
        require_shape(targets, list, f"{location}.targets", nullable=True)
        for index, target in enumerate(targets or []):
            require_shape(target, dict, f"{location}.targets[{index}]")

    templating = spec.get("templating")
    require_shape(templating, dict, f"{root_path}.templating", nullable=True)
    variables = (templating or {}).get("list")
    require_shape(variables, list, f"{root_path}.templating.list", nullable=True)
    for index, variable in enumerate(variables or []):
        location = f"{root_path}.templating.list[{index}]"
        require_shape(variable, dict, location)
        if variable.get("includeAll"):
            require_shape(variable.get("allValue"), str, f"{location}.allValue", nullable=True)
    return panels


def rate_call_spans(expr: str) -> list[tuple[str, int, int]]:
    """[(function, start, end)] for each rate/irate/increase call, end just past its closing paren.

    Span-based, because both rules that use it are per-call and the string-level shortcuts are
    wrong in opposite directions:

    * "does the expression contain $__rate_interval anywhere" passes
      `rate(a_total[$__rate_interval]) + rate(b_total[5m])`, whose second call is exactly what the
      rule should flag for review;
    * "count parentheses before the metric" decides `sum(rate(a[$__rate_interval])) / sum(b_total)`
      has `b_total` inside a rate call, because it cannot see that the earlier call already closed.
    """
    spans: list[tuple[str, int, int]] = []
    for match in RATE_FUNCS.finditer(expr):
        depth = 0
        index = match.end() - 1  # the opening paren
        while index < len(expr):
            if expr[index] == "(":
                depth += 1
            elif expr[index] == ")":
                depth -= 1
                if depth == 0:
                    spans.append((match.group(1), match.start(), index + 1))
                    break
            index += 1
        else:
            # Unbalanced input: treat the remainder as the call rather than dropping it, so a
            # malformed query is still inspected instead of silently passing.
            spans.append((match.group(1), match.start(), len(expr)))
    return spans


def locate_spec(model: Any) -> tuple[dict[str, Any], str]:
    """Unwrap the full response and then the stored resource, keeping the source JSON path."""
    path = "$"
    require_shape(model, dict, path)
    if "dashboard" in model and "meta" in model:
        # The reader also emits a derived panel_view. Only the native dashboard is authoritative.
        model, path = model["dashboard"], "$.dashboard"
        require_shape(model, dict, path)
    if "spec" in model and "apiVersion" in model:
        model, path = model["spec"], path + ".spec"
        require_shape(model, dict, path)
    return cast(dict[str, Any], model), path


def panel_findings(panel: dict[str, Any], where: str) -> Iterator[Finding]:
    """Suggest presentation checks and flag missing targets for review."""
    defaults = (panel.get("fieldConfig") or {}).get("defaults") or {}
    ptype = panel.get("type")
    if (ptype == "library-panel" or panel.get("libraryPanel")) and not panel.get("targets"):
        yield Finding("panel-library-unresolved", where,
                      "resolve the shared library panel before checking its presentation and queries")
        return
    querying = ptype not in NON_QUERYING

    if not (panel.get("title") or "").strip():
        yield Finding("panel-title", where, "no title; consider whether the panel needs a visible label")
    if not (panel.get("description") or "").strip():
        yield Finding("panel-description", where, "no description; add a tooltip if interpretation needs context")
    if ptype in UNIT_BEARING and not defaults.get("unit"):
        yield Finding("panel-units", where,
                      f"{ptype} panel has no default unit; inspect field overrides and rendered units")
    if querying and not (panel.get("targets") or []):
        yield Finding("panel-no-targets", where, "panel has no targets; review its data source and intended behavior")
    if querying and "noValue" not in defaults:
        yield Finding("panel-no-value", where,
                      "no default 'No value' text; inspect rendered empty-data behavior before changing it")


def datasource_findings(panel: dict[str, Any], where: str) -> Iterator[Finding]:
    """Portability is decided per datasource reference, and a target may override the panel's.

    Checking only the panel level passes a dashboard whose panel says ${datasource} while one
    target names a uid -- Grafana uses the target's, so the model breaks on another instance.
    """
    references: list[tuple[str, Any]] = [("panel", panel.get("datasource"))]
    references += [(f"target {target.get('refId', '?')}", target.get("datasource"))
                   for target in panel.get("targets") or []]
    for scope, datasource in references:
        if not isinstance(datasource, dict):
            continue
        uid = datasource.get("uid")
        if isinstance(uid, str) and not VARIABLE.search(uid) and uid not in BUILTIN_DS:
            yield Finding("panel-datasource", where,
                          f"{scope} names a literal data-source uid {uid!r}; verify its binding "
                          f"if cross-instance portability is required")


def _counter_finding(name: str, location: str) -> Finding:
    return Finding("target-counter-agg", location,
                   f"counter-like name {name!r} is outside rate/irate/increase; "
                   f"verify metric type and intent (presence, counts, resets, and lifetime "
                   f"totals can legitimately read it directly)")


def _rate_finding(call: str, location: str) -> Finding:
    return Finding("target-rate-interval", location,
                   f"{call[:60]!r} uses a fixed or non-rate window; review the intended "
                   f"horizon and scrape cadence before choosing $__rate_interval")


def _input_limit(expression: str) -> str | None:
    if len(expression) > MAX_TEXT:
        return "expression_truncated"
    depth = tokens = 0
    for match in TOKEN.finditer(expression):
        if match.lastgroup == "comment":
            continue
        tokens += 1
        if tokens > MAX_TOKENS:
            return "promql_token_limit"
        if match.lastgroup == "string":
            continue
        token = match[0]
        if token in ("(", "[", "{"):
            depth += 1
            if depth > MAX_DEPTH:
                return "promql_depth_limit"
        elif token in (")", "]", "}"):
            depth -= 1
    return None


def _code_only(expression: str) -> str:
    """Mask quoted values and comments without changing source offsets."""
    return TOKEN.sub(
        lambda match: " " * len(match[0]) if match.lastgroup in ("string", "comment") else match[0],
        expression,
    )


def _text_query_findings(expr: str, location: str) -> Iterator[Finding]:
    """Portable checks for PromQL text without resolving variables."""
    query_code = _code_only(expr)
    spans = rate_call_spans(query_code)
    for function, start, end in spans:
        windows = {w.strip() for w in RANGE_SELECTOR.findall(query_code[start:end])}
        if not windows or windows & {"$__rate_interval", "${__rate_interval}"}:
            continue
        if function == "increase" and windows <= {"$__range", "${__range}"}:
            continue
        yield _rate_finding(expr[start:end], location)
    # Preserve offsets while excluding templates and label names. TOKEN keeps colon-delimited
    # recording rule names intact, so a suffix inside a rule name cannot trigger this check.
    metric_text = VARIABLE.sub(lambda m: " " * len(m[0]), query_code)
    metric_text = LABEL_CONTEXT.sub(lambda m: " " * len(m[0]), metric_text)
    for match in TOKEN.finditer(metric_text):
        if (match[0].endswith("_total") and ":" not in match[0]
                and not any(start <= match.start() < end for _, start, end in spans)):
            yield _counter_finding(match[0], location)
            break


def _query_analysis(expr: str) -> tuple[str, list[str]]:
    """Check input limits and report unresolved templates without guessing values."""
    if limit := _input_limit(expr):
        return "not_checked", [limit]
    gaps = ["promql_template_unresolved"] if VARIABLE.search(expr) else []
    return "text_heuristic", gaps


def query_findings(
    panel: dict[str, Any], where: str, *, query_analysis: list[dict[str, Any]] | None = None
) -> Iterator[Finding]:
    """Inspect targets whose effective datasource reference is typed `prometheus`."""
    for target in panel.get("targets") or []:
        expr = target.get("expr") or target.get("query") or ""
        if not isinstance(expr, str) or not expr:
            continue
        location = f"{where} [{target.get('refId', '?')}]"
        datasource = target.get("datasource")
        if datasource is None:
            datasource = panel.get("datasource")
        if not isinstance(datasource, dict) or not datasource.get("type"):
            if query_analysis is not None:
                query_analysis.append({"location": location, "mode": "not_checked", "gaps": ["datasource_type_unknown"]})
            yield Finding("target-datasource-unknown", location, "query unchecked until the datasource type is known")
            continue
        if datasource["type"] != "prometheus":
            continue
        mode, gaps = _query_analysis(expr)
        if query_analysis is not None:
            query_analysis.append({"location": location, "mode": mode, "gaps": gaps})
        if mode == "text_heuristic":
            yield from _text_query_findings(expr, location)


def duplicate_panel_id_findings(spec: dict[str, Any], root_path: str) -> Iterator[Finding]:
    """Report ambiguous selections without requiring draft panels to have assigned IDs."""
    first: dict[int, str] = {}
    for location, panel in walk_panels(spec.get("panels"), f"{root_path}.panels", include_rows=True):
        panel_id = panel.get("id")
        if type(panel_id) is not int or panel_id <= 0:
            continue
        label = panel.get("_element") or panel.get("title")
        if isinstance(label, str) and label:
            location += f" ({label!r})"
        if panel_id in first:
            yield Finding("duplicate-panel-id", f"panel id={panel_id}",
                          f"{first[panel_id]} and {location} share ID {panel_id}. "
                          "Panel selection and rendering are ambiguous.")
        else:
            first[panel_id] = location


def template_findings(spec: dict[str, Any]) -> Iterator[Finding]:
    for variable in (spec.get("templating") or {}).get("list") or []:
        if variable.get("includeAll") and not (variable.get("allValue") or "").strip():
            yield Finding("template-all-value", f"${variable.get('name', '?')}",
                          "'Include All' has no custom all value; inspect expansion size and query "
                          "semantics before choosing a dialect-appropriate value")


def tag_findings(spec: dict[str, Any]) -> Iterator[Finding]:
    # Tags support discovery regardless of whether the dashboard is provisioned or UI-managed.
    if not (spec.get("tags") or []):
        yield Finding("dashboard-tags", "dashboard", "no tags; add them only if useful for discovery or required by local policy")


def check(spec: dict[str, Any], *, query_analysis: list[dict[str, Any]] | None = None) -> list[Finding]:
    """Return heuristic Findings, panel by panel, then dashboard-wide.

    Run validate_shape() first: the shared walk checks only the shapes it traverses, not the fields
    inside a panel (title, fieldConfig, targets) or the templating list.
    """
    return _check_panels(spec, (panel for _, panel in walk_panels(spec.get("panels"), "$.panels")),
                         query_analysis=query_analysis)


def _check_panels(
    spec: dict[str, Any],
    panels: Iterable[dict[str, Any]],
    *,
    root_path: str = "$",
    query_analysis: list[dict[str, Any]] | None = None,
) -> list[Finding]:
    findings: list[Finding] = []
    for panel in panels:
        where = (panel.get("title") or "").strip() or f"panel id={panel.get('id')}"
        for rules in (panel_findings, datasource_findings):
            findings.extend(rules(panel, where))
        findings.extend(query_findings(panel, where, query_analysis=query_analysis))
    findings.extend(duplicate_panel_id_findings(spec, root_path))
    findings.extend(template_findings(spec))
    findings.extend(tag_findings(spec))
    return findings


def print_json_report(
    *,
    title: Any = None,
    panel_count: int | None = None,
    findings: Sequence[Finding] = (),
    errors: Sequence[dict[str, str]] = (),
    query_analysis: Sequence[dict[str, Any]] = (),
) -> None:
    """Emit the same envelope for a completed check or a refusal, without mixing prose into stdout."""
    print(json.dumps({
        "ok": not errors,
        "coverage": "static_hygiene_only",
        "title": title if isinstance(title, str) else None,
        "panel_count": panel_count,
        "findings": [finding.as_report() for finding in findings],
        "query_analysis": list(query_analysis),
        "errors": list(errors),
    }, ensure_ascii=True))


def main(argv: list[str] | None = None) -> int:
    # The report echoes dashboard and panel titles; captured stdout (an agent's Bash, CI, `> log`)
    # may default to a legacy code page that cannot encode them; exit 1 must mean review findings.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("path", help="dashboard JSON from a model, API resource, legacy GET or full grafana_read.py response")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="report format (default: text)")
    parser.add_argument("--quiet", action="store_true", help="print only the text summary; JSON keeps all findings")
    args = parser.parse_args(argv)

    def cannot_check(code: str, detail: str) -> int:
        if args.format == "json":
            print_json_report(errors=[{"code": code, "detail": detail}])
        else:
            print(detail, file=sys.stderr)
        return 2

    try:
        with open(args.path, encoding="utf-8") as handle:
            model = json.load(handle)
    except (OSError, ValueError, RecursionError) as exc:  # deep nesting overflows the JSON decoder
        code = ("input_read_error" if isinstance(exc, OSError) else
                "input_too_deep" if isinstance(exc, RecursionError) else "invalid_json")
        return cannot_check(code, f"cannot check {args.path}: {exc}")

    try:
        spec, root_path = locate_spec(model)
        if "elements" in spec or "layout" in spec:
            reader = _load_reader()
            try:
                spec = reader.v2_panel_view(spec)
            except reader.SafeError as error:
                return cannot_check(
                    "unsupported_v2",
                    f"cannot map this V2 dashboard ({error}); validate it with grafana/dashboard-linter "
                    "(v0.5.2+ reads V2), or report the validation gap; keep its stored version.",
                )
            root_path += "(v2 mapped)"
        if "panels" not in spec:
            return cannot_check("unsupported_model", "no `panels` key: this does not look like a Classic/V1 dashboard model")
        panels = validate_shape(spec, root_path)
        query_analysis: list[dict[str, Any]] = []
        findings = _check_panels(spec, panels, root_path=root_path, query_analysis=query_analysis)
        panel_count = len(panels)
    except (InputShapeError, RecursionError) as exc:  # rows nested past the recursion limit overflow the walk
        code = "input_too_deep" if isinstance(exc, RecursionError) else "invalid_shape"
        return cannot_check(code, f"cannot check {args.path}: {exc}")

    raw_title = spec.get("title")
    title = raw_title if isinstance(raw_title, str) and raw_title else "<untitled>"
    review_count = sum(finding.severity == "review" for finding in findings)
    if args.format == "json":
        print_json_report(title=title, panel_count=panel_count, findings=findings,
                          query_analysis=query_analysis)
        return 1 if review_count else 0
    if not args.quiet:
        for finding in findings:
            print(f"{finding.rule} [{finding.severity}]: {finding.where}\n    {finding.detail}")
        if findings:
            print()
    print(f"{title!r}: {review_count} review-required, {len(findings) - review_count} advisory "
          f"finding(s) across {panel_count} panel(s)")
    return 1 if review_count else 0


if __name__ == "__main__":
    sys.exit(main())
