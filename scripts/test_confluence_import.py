"""Offline tests for skills/operational-docs/scripts/confluence_to_runbook.py.

The converter turns a human-supplied Confluence export (view/export HTML preferred; storage-format
XHTML best-effort) into a DRAFT runbook in the template shape. The contract under test:

  * the draft's frontmatter carries exactly the runbook template's key set, with the import
    invariants pinned: status draft, version 1, both dates null, empty verification evidence;
  * recognizable source headings land in the matching template slot; unrecognized content lands in
    an explicit "Imported content (unmapped)" section — nothing is silently dropped;
  * every imported fenced command block carries an [unverified] marker;
  * Confluence macro elements (<ac:...>/<ri:...>) are counted and reported as conversion losses in
    the provenance, never silently mangled;
  * provenance (source file, title, optional URL, loss counts) is stamped into the draft.

Written before the converter existed and confirmed failing (fails-without-the-change rule).
Pure stdlib; run directly when the converter or its import contract changes. Gate A does not run
component tests.
"""

from __future__ import annotations

import datetime
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

from testkit import frontmatter_block, load_path

ROOT = Path(__file__).resolve().parents[1]
CONVERTER = ROOT / "skills" / "operational-docs" / "scripts" / "confluence_to_runbook.py"
converter = load_path(CONVERTER, "confluence_to_runbook")
# The published `schemas/runbook-frontmatter-v1.schema.json` was removed in the 2026-09-02
# retention pass, so the template is the frontmatter contract now.
# Pinning the converter to the template is the stronger binding anyway: the template is the file a
# human copies, so a converter that agrees with it agrees with what runbooks actually look like.
TEMPLATE_PATH = ROOT / "skills" / "operational-docs" / "assets" / "runbook-template.md"

def template_frontmatter_keys() -> list[str]:
    """Top-level keys between the runbook template's first two `---` fences."""
    return re.findall(r"(?m)^([a-z_][a-z0-9_]*):", frontmatter_block(TEMPLATE_PATH.read_text(encoding="utf-8")))

VIEW_HTML = """<html><head><title>Restart the checkout worker</title></head><body>
<h1>Restart the checkout worker</h1>
<h2>When to use this</h2>
<p>The checkout-worker-stalled alert fired, or queue depth keeps growing.</p>
<h2>Before you start</h2>
<ul><li>VPN connected</li><li>cf CLI v8 logged in to pcf-east</li></ul>
<h2>Steps</h2>
<ol><li>Check the worker state.</li></ol>
<pre>cf app checkout-worker</pre>
<h2>Rollback</h2>
<p>No rollback needed; the restart is the reset.</p>
<h2>Escalation</h2>
<p>Page the payments team after two failed restarts.</p>
<h2>Background reading</h2>
<p>Original design doc lives in the architecture space.</p>
<ac:structured-macro ac:name="jira"><ac:parameter ac:name="key">PAY-123</ac:parameter></ac:structured-macro>
</body></html>"""


class ConverterResult(NamedTuple):
    returncode: int
    stdout: str
    stderr: str


def invoke_converter(argv: list[str], process_encoding: str | None) -> ConverterResult:
    """Use a real interpreter when the test checks an OS exit status or a pipe encoding."""
    if process_encoding is not None:
        proc = subprocess.run(
            [sys.executable, str(CONVERTER), *argv], capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": process_encoding}, timeout=30, check=False,
        )
        return ConverterResult(proc.returncode, proc.stdout, proc.stderr)

    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        try:
            code = converter.main(argv)
        except SystemExit as error:  # argparse exits on invalid input.
            if not isinstance(error.code, int):
                raise
            code = error.code
    return ConverterResult(code, stdout.getvalue(), stderr.getvalue())


def run_converter(content: str | None, *args: str, name: str = "page.html", output: str = "draft.md",
                  process_encoding: str | None = None, existing: str | None = None) -> tuple[ConverterResult, str | None]:
    """Run the converter on a source file called `name`, whose suffix selects page JSON or HTML.

    `content=None` leaves the source uncreated. Returns (proc, draft), the draft None when no output
    file exists.
    """
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / name
        out = Path(tmp) / output
        if content is not None:
            src.write_text(content, encoding="utf-8")
        if existing is not None:
            out.write_text(existing, encoding="utf-8")
        proc = invoke_converter([str(src), "-o", str(out), "--service-id", "checkout-worker", *args], process_encoding)
        draft = out.read_text(encoding="utf-8") if out.exists() else None
    return proc, draft


def frontmatter_fields(draft: str) -> dict[str, str]:
    """Parse the draft's flat YAML frontmatter into raw string values."""
    return dict(re.findall(r"(?m)^([a-z_][a-z0-9_]*):[ \t]*(.*)$", frontmatter_block(draft)))


def slot_text(draft: str, slot: str) -> str:
    return draft.split(f"## {slot}\n\n", 1)[1].split("\n## ", 1)[0]


class ConverterTest(unittest.TestCase):
    def convert(self, content: str, *args: str, **options) -> tuple[ConverterResult, str]:
        """run_converter that requires success: exit 0 and a written draft."""
        proc, draft = run_converter(content, *args, **options)
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIsNotNone(draft)
        return proc, draft


class ConfluenceImportTest(ConverterTest):
    def test_view_export_produces_an_attributed_unverified_runbook_draft(self) -> None:
        source_url = "https://example.atlassian.net/wiki/pages/123"
        proc, draft = self.convert(VIEW_HTML, "--source-url", source_url, process_encoding="utf-8")

        with self.subTest("frontmatter"):
            fields = frontmatter_fields(draft)
            self.assertEqual(sorted(fields), sorted(template_frontmatter_keys()))
            self.assertEqual(fields["schema_version"], "1")
            self.assertEqual(fields["status"], "draft")
            self.assertEqual(fields["version"], "1")
            self.assertEqual(fields["last_reviewed"], "null")
            self.assertEqual(fields["last_verified"], "null")
            self.assertEqual(fields["verification_evidence"], "[]")
            self.assertEqual(fields["runbook_id"], "restart-the-checkout-worker")
            self.assertEqual(json.loads(fields["service_id"]), "checkout-worker")
            self.assertEqual(fields["source_revision"], "<repository@short-commit or reviewed release identifier>")

        for slot, content in [
            ("Trigger", "checkout-worker-stalled"),
            ("Prerequisites", "VPN connected"),
            ("Procedure", "Check the worker state"),
            ("Rollback / cleanup", "the restart is the reset"),
            ("Escalation", "payments team"),
            ("Imported content (unmapped)", "architecture space"),
        ]:
            with self.subTest(slot=slot):
                self.assertIn(content, slot_text(draft, slot))

        with self.subTest("imported command"):
            self.assertIn("cf app checkout-worker", draft)
            self.assertIn("[unverified]", draft.split("cf app checkout-worker", 1)[1][:300])
        with self.subTest("provenance"):
            self.assertIn(source_url, draft)
            self.assertIn("page.html", draft)
        for name, output in (("draft", draft), ("stdout", proc.stdout)):
            with self.subTest(macro_report=name):
                self.assertRegex(output, r"(?m)Confluence macros dropped \(not convertible\): 1$")
        with self.subTest("incident history"):
            self.assertIn("Follow-up (disposition / PR or evidence reference)", draft)
            self.assertNotIn("update id", draft.lower())
            self.assertNotIn("ol_ id", draft.lower())

    def test_invalid_service_id_fails_without_writing_a_draft(self) -> None:
        proc, draft = run_converter(VIEW_HTML, "--service-id", "checkout\ninjected: true")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIsNone(draft)
        self.assertIn("service-id", proc.stderr)

    def test_empty_owner_fails_without_writing_a_draft(self) -> None:
        for owner in ("", "   "):
            with self.subTest(owner=owner):
                proc, draft = run_converter(VIEW_HTML, "--owner", owner)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIsNone(draft)
                self.assertIn("owner", proc.stderr)

    def test_owner_is_serialized_as_one_yaml_scalar(self) -> None:
        _, draft = self.convert(VIEW_HTML, "--owner", "ops\ninjected: true")
        fields = frontmatter_fields(draft)
        self.assertEqual(sorted(fields), sorted(template_frontmatter_keys()))
        self.assertNotIn("injected", fields)
        self.assertEqual(json.loads(fields["owner"]), "ops\ninjected: true")

    def test_explicit_recovery_headings_win_over_generic_step_words(self) -> None:
        _, draft = self.convert(
            "<h1>Recovery</h1>"
            "<h2>Rollback steps</h2><p>Restore the previous artifact.</p>"
            "<h2>Verification steps</h2><p>Confirm healthy traffic.</p>"
        )
        procedure = slot_text(draft, "Procedure")
        self.assertIn("Restore the previous artifact.", slot_text(draft, "Rollback / cleanup"))
        self.assertIn("Confirm healthy traffic.", slot_text(draft, "Verification"))
        self.assertNotIn("Restore the previous artifact.", procedure)
        self.assertNotIn("Confirm healthy traffic.", procedure)

    def test_nested_headings_keep_steps_with_their_nearest_meaningful_section(self) -> None:
        proc, draft = self.convert(
            "<h1>Recovery</h1>"
            "<h2>Procedure</h2><h3>Step 1</h3><p>Apply the replacement.</p>"
            "<h2>Rollback</h2><h3>Step 1</h3><pre>restore previous</pre>"
            "<h4>Region A</h4><h6>Instructions</h6><p>Drain the replacement.</p>"
            "<h3>Step 1: Contact the service owner</h3><p>Ask who holds the rollback lock.</p>"
            "<h3>Step 2: Reapply the fix</h3><p>Reload the prior release.</p>"
            "<h3>Verification steps</h3><h4>Step 1</h4><p>Check restored traffic.</p>"
            "<h3>Region B</h3><p>Restore the replica.</p>"
            "<h2>Background reading</h2><h3>History</h3><p>Original design notes.</p>"
            "<h2>Steps</h2><p>Restart the worker.</p>"
        )
        placements = {
            "Apply the replacement.": "Procedure",
            "restore previous": "Rollback / cleanup",
            "Drain the replacement.": "Rollback / cleanup",
            "Ask who holds the rollback lock.": "Rollback / cleanup",
            "Reload the prior release.": "Rollback / cleanup",
            "Check restored traffic.": "Verification",
            "Restore the replica.": "Rollback / cleanup",
            "Original design notes.": "Imported content (unmapped)",
            "Restart the worker.": "Procedure",
        }
        for content, slot in placements.items():
            with self.subTest(content=content):
                self.assertIn(content, slot_text(draft, slot))
                self.assertEqual(1, draft.count(content))
        self.assertIn("“Step 1” -> Rollback / cleanup", proc.stdout)
        self.assertIn("“History” -> Imported content (unmapped)", proc.stdout)
        self.assertIn("Rollback", slot_text(draft, "Verification"))
        self.assertIn("Background reading", slot_text(draft, "Imported content (unmapped)"))

    def test_repeated_steps_keep_their_own_branch_conditions(self) -> None:
        proc, draft = self.convert(
            "<h1>Recovery</h1><h2>Procedure</h2>"
            "<h3>If primary is healthy</h3><h4>Step 1</h4><p>Use path A.</p>"
            "<h3>If primary is unhealthy</h3><h4>Step 1</h4><p>Use path B.</p>"
        )
        before_a, after_a = slot_text(draft, "Procedure").split("Use path A.")
        before_b, _ = after_a.split("Use path B.")
        self.assertIn("If primary is healthy", before_a)
        self.assertNotIn("If primary is unhealthy", before_a)
        self.assertIn("If primary is unhealthy", before_b)
        self.assertNotIn("If primary is healthy", before_b)
        self.assertRegex(proc.stdout, r"If primary is healthy.*Step 1.* -> Procedure")
        self.assertRegex(proc.stdout, r"If primary is unhealthy.*Step 1.* -> Procedure")

    def test_heading_only_instructions_stay_in_sequence_and_keep_their_condition(self) -> None:
        proc, draft = self.convert(
            "<h1>Recovery</h1><h2>Procedure</h2><h3>If the primary fails</h3>"
            "<h4>Step 1</h4><p>Inspect the queue.</p>"
            "<h4>Step 2: Stop if the queue is still draining</h4>"
            "<h4>Step 3</h4><p>Check pending work.</p>"
            "<h2>Background</h2><h3>Never discard pending work</h3>"
        )
        procedure = slot_text(draft, "Procedure")
        between = procedure.split("Inspect the queue.")[1].split("Check pending work.")[0]
        self.assertIn("Step 2: Stop if the queue is still draining", between)
        self.assertIn("[unverified]", between)
        self.assertRegex(proc.stdout, "If the primary fails.*Step 2: Stop.* -> Procedure")
        self.assertIn("Never discard pending work", slot_text(draft, "Imported content (unmapped)"))

    def test_top_level_steps_stay_in_order_despite_topic_keywords(self) -> None:
        _, draft = self.convert(
            "<h1>Recovery</h1><h2>Step 1: Inspect</h2>"
            "<h2>Step 2: Confirm the target</h2><h2>Step 3: Contact the owner</h2>"
        )
        procedure = slot_text(draft, "Procedure")
        self.assertLess(procedure.index("Step 1"), procedure.index("Step 2"))
        self.assertLess(procedure.index("Step 2"), procedure.index("Step 3"))

    def test_heading_links_keep_their_labels_and_do_not_influence_slot_selection(self) -> None:
        proc, draft = self.convert(
            '<h1><a href="home">Recovery</a></h1>'
            '<h2><a href="/contact">Procedure</a></h2>'
            '<h3>Step 1: Open <a href="/rollback guide">the <em>guide</em></a> or '
            '<a href="#backup">[backup]</a></h3><p>Inspect the queue.</p>'
            '<h3>Step 2: <a href="javascript:bad">Stop</a></h3>'
        )
        self.assertIn("[Recovery](<home>)", draft)
        procedure = slot_text(draft, "Procedure")
        self.assertIn("[Procedure](</contact>)", procedure)
        self.assertIn(r"Open [the guide](</rollback%20guide>) or [\[backup\]](<#backup>)", procedure)
        self.assertIn("Step 2: Stop", procedure)
        for output in (draft, proc.stdout):
            self.assertNotIn("javascript:", output)
            self.assertIn("Unusable link or image destinations: 1", output)

    def test_code_fence_is_longer_than_backticks_inside_the_command(self) -> None:
        command = "cat <<'EOF'\n```\nliteral document sample\n```\nEOF"
        _, draft = self.convert("<h1>Recovery</h1><h2>Procedure</h2><pre>" + command + "</pre>")
        procedure = slot_text(draft, "Procedure")
        self.assertIn("````\n" + command + "\n````", procedure)
        self.assertEqual(1, procedure.count("*Imported command — [unverified] until rehearsed on the target.*"))

    def test_ordered_list_numbers_survive_and_flattened_tables_are_reported(self) -> None:
        proc, draft = self.convert(
            '<h1>Recovery</h1><h2>Procedure</h2><ol start="3">'
            '<li>Inspect.</li><li>If unsafe, return to step 3.</li></ol>'
            '<table><tr><th>State</th><th>Action</th></tr>'
            '<tr><td>Running</td><td>Wait</td></tr></table>'
        )
        procedure = slot_text(draft, "Procedure")
        self.assertIn("3. Inspect.", procedure)
        self.assertIn("4. If unsafe, return to step 3.", procedure)
        for output in (draft, proc.stdout):
            self.assertIn("HTML tables flattened: 1", output)

    def test_ordered_numbers_attach_to_paragraph_wrapped_items_with_a_nested_list(self) -> None:
        _, draft = self.convert(
            '<h1>Recovery</h1><h2>Procedure</h2><ol start="3">'
            '<li><p>Inspect.</p><ul><li>Check the dependency.</li></ul></li>'
            '<li><p>Continue.</p></li></ol>'
        )
        procedure = slot_text(draft, "Procedure")
        self.assertIn("3. Inspect.", procedure)
        self.assertIn("\n   - Check the dependency.\n", procedure)
        self.assertIn("4. Continue.", procedure)

    def test_list_continuations_and_nested_commands_stay_with_their_step(self) -> None:
        _, draft = self.convert(
            '<h1>Recovery</h1><h2>Procedure</h2><ol start="10">'
            '<li><p>Inspect.</p><ul><li><p>Check.</p><pre>cf app worker</pre></li></ul>'
            '<p>Only then continue.</p></li><li>Finish.</li></ol><p>Outside.</p>'
        )
        self.assertIn("10. Inspect.\n\n    - Check.", draft)
        self.assertIn("\n      ```\n      cf app worker\n      ```", draft)
        self.assertIn("\n    Only then continue.\n\n11. Finish.\n\nOutside.", draft)

    def test_explicit_and_reversed_step_labels_survive_markdown(self) -> None:
        cases = [
            ('<ol><li value="5">Five.</li><li>Six.</li></ol>', '5. Five.\n\n6. Six.'),
            ('<ol reversed start="5"><li>Five.</li><li>Four.</li></ol>', '- **5.** Five.\n\n- **4.** Four.'),
            ('<ol reversed><li>Two.</li><li>One.</li></ol>', '- **2.** Two.\n\n- **1.** One.'),
            ('<ol><li>One.</li><li value="5">Five.</li><li>Six.</li></ol>',
             '- **1.** One.\n\n- **5.** Five.\n\n- **6.** Six.'),
            ('<ol reversed><li>Three.<ul><li>Child.</li></ul></li>'
             '<li value="7">Seven.</li><li>Six.</li></ol>',
             '- **3.** Three.\n\n  - Child.\n\n- **7.** Seven.\n\n- **6.** Six.'),
        ]
        for html, expected in cases:
            with self.subTest(html=html):
                _, draft = self.convert('<h1>Recovery</h1><h2>Procedure</h2>' + html)
                self.assertIn(expected, draft)

    def test_missing_output_parent_is_created_for_first_import(self) -> None:
        self.convert(VIEW_HTML, output="docs/runbooks/draft.md")

    def test_unreadable_input_fails_loudly(self) -> None:
        # Both paths live in a real temp dir so the case stays cross-platform; the source path never exists.
        proc, draft = run_converter(None, name="nonexistent/page.html", process_encoding="utf-8")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("cannot read", proc.stderr)
        self.assertIsNone(draft, "no draft may be written on failure")

    def test_title_with_inline_image_preserves_word_spacing(self) -> None:
        _, draft = self.convert(
            '<title>Restart <img src="https://confluence.example/icon.png"> worker</title>'
            '<h2>Procedure</h2><p>Drain traffic.</p>'
        )
        self.assertIn("\n# Runbook: Restart worker\n", draft)
        self.assertIn("\nrunbook_id: restart-worker\n", draft)
        self.assertIn("Image attachments not copied: 1", draft)


class ConfluenceContentTest(ConverterTest):
    def test_code_line_breaks_preserve_exact_command_lines(self) -> None:
        commands = ("cf app demo", "  cf events demo", "", "cf logs demo --recent")
        expected = "\n".join(commands)
        for line_break in ("\n", "<br>", "<br/>"):
            for nested_code in (False, True):
                with self.subTest(line_break=line_break, nested_code=nested_code):
                    content = line_break.join(commands)
                    if nested_code:
                        content = f"<code>{content}</code>"
                    _, draft = self.convert(
                        "<h1>Recovery</h1><h2>Procedure</h2><pre>" + content + "</pre>"
                    )
                    procedure = slot_text(draft, "Procedure")
                    self.assertEqual([expected], re.findall(r"(?ms)^```\n(.*?)\n```$", procedure))
                    self.assertEqual(1, procedure.count(
                        "*Imported command — [unverified] until rehearsed on the target.*"
                    ))

    def test_suppressed_code_content_does_not_add_line_breaks(self) -> None:
        proc, draft = self.convert(
            "<h1>Recovery</h1><h2>Procedure</h2><pre>cf app demo"
            "<svg>hidden<br/></svg>"
            "<ac:structured-macro>hidden<br></ac:structured-macro>"
            "\ncf events demo</pre>"
        )
        self.assertEqual(
            ["cf app demo\ncf events demo"],
            re.findall(r"(?ms)^```\n(.*?)\n```$", slot_text(draft, "Procedure")),
        )
        self.assertIn("Unsupported media dropped: 1", proc.stdout)
        self.assertIn("Confluence macros dropped (not convertible): 1", proc.stdout)

    def test_titles_remain_one_literal_heading_before_the_import_warning(self) -> None:
        cases = (
            ("Restart payments", "Restart payments", "Restart payments", "restart-payments"),
            ("Recovery&#13;&#10;&#9;## Verification", "Recovery ## Verification",
             r"Recovery \#\# Verification", "recovery-verification"),
            ("Recovery&#10;```sh&#10;danger-command&#10;```", "Recovery ```sh danger-command ```",
             r"Recovery \`\`\`sh danger\-command \`\`\`", "recovery-sh-danger-command"),
            ("Recovery&#x2028;~~~sh&#10;danger-command&#10;~~~", "Recovery ~~~sh danger-command ~~~",
             r"Recovery \~\~\~sh danger\-command \~\~\~", "recovery-sh-danger-command"),
        )
        for tag in ("h1", "title"):
            for encoded, semantic, rendered, runbook_id in cases:
                with self.subTest(tag=tag, encoded=encoded):
                    proc, draft = self.convert(f'<{tag}>{encoded}</{tag}><p>Ordinary body.</p>')
                    prefix, warning, remainder = draft.partition("> **Imported draft.**")
                    self.assertTrue(warning)
                    self.assertEqual(
                        f"\n# Runbook: {rendered}\n\n", prefix.split("\n---\n", 1)[1],
                    )
                    fields = frontmatter_fields(draft)
                    self.assertEqual(sorted(template_frontmatter_keys()), sorted(fields))
                    self.assertEqual(runbook_id, fields["runbook_id"])
                    self.assertIn(f"“{semantic}”", proc.stdout.splitlines()[0])
                    self.assertIn(f"- Source page title: “{rendered}”", draft)
                    self.assertIn("Ordinary body.", remainder)

    def test_image_labels_cannot_create_markdown_headings_or_command_fences(self) -> None:
        for attribute, label in (
            ("diagram&#10;## Verification", r"diagram \#\# Verification"),
            ("diagram&#13;&#10;&#9;&#x2028;## Verification", r"diagram \#\# Verification"),
            ("diagram&#10;```sh&#10;danger-command&#10;```",
             r"diagram \`\`\`sh danger\-command \`\`\`"),
            ("diagram&#10;~~~sh&#10;danger-command&#10;~~~",
             r"diagram \~\~\~sh danger\-command \~\~\~"),
        ):
            with self.subTest(attribute=attribute):
                proc, draft = self.convert(
                    '<p>Before.</p><img src="diagram.png" alt="' + attribute + '">'
                    '<p>Ordinary following content.</p>'
                )
                self.assertEqual(
                    f"Before.\n\nImage: [{label}](<diagram.png>)\n\nOrdinary following content.\n",
                    slot_text(draft, "Purpose & scope"),
                )
                self.assertIn("Image attachments not copied: 1", proc.stdout)

    def test_inline_code_uses_a_longer_delimiter_and_literal_angle_brackets(self) -> None:
        _, draft = self.convert('<p>Run <code>show `field` &lt;name&gt;</code> or <tt>``raw``</tt>.</p>')
        self.assertIn("Run ``show `field` <name>`` or ``` ``raw`` ```.", draft)

    def test_linked_image_preserves_both_destinations_without_nested_markdown(self) -> None:
        _, draft = self.convert('<p>Open <a href="guide.html"><img src="map.png" alt="Map"></a> here.</p>')
        self.assertIn("[Map](<guide.html>)", draft)
        self.assertIn("](<map.png>)", draft)
        self.assertEqual(draft.count("map.png"), 1)

    def test_title_and_command_images_never_supply_command_text(self) -> None:
        proc, draft = self.convert(
            '<title>Recovery<img alt="badge" src="header.png"></title>'
            '<h2>Procedure</h2><pre>first\nbefore<img src="map.png" alt="map">after</pre><p>Next step.</p>'
        )
        self.assertIn("# Runbook: Recovery\n", draft)
        self.assertNotIn("header.png", slot_text(draft, "Purpose & scope"))
        procedure = slot_text(draft, "Procedure")
        self.assertNotIn("beforeafter", procedure)
        self.assertIn("`first`  \n`before`", procedure)
        self.assertLess(procedure.index("before"), procedure.index("map.png"))
        self.assertLess(procedure.index("map.png"), procedure.index("after"))
        self.assertLess(procedure.index("after"), procedure.index("Next step."))
        self.assertIn("[unverified]", procedure)
        for output in (draft, proc.stdout):
            self.assertIn("Image attachments not copied: 2", output)

    def test_inline_markup_cannot_change_a_command_written_in_prose(self) -> None:
        _, draft = self.convert(
            '<h1>Recovery</h1><h2>Procedure</h2>'
            '<p>Run cf map-route <strong>APP</strong>-blue example.com, then cf restart '
            '&lt;app&gt; and <code>cf logs &lt;app&gt; --recent</code>.</p>'
            '<table><tr><td>Running</td><td>Wait</td></tr></table>'
        )
        procedure = slot_text(draft, "Procedure")
        self.assertIn("APP-blue example.com", procedure)
        self.assertIn(r"cf restart \<app\>", procedure)
        self.assertIn("`cf logs <app> --recent`", procedure)
        self.assertIn("Running | Wait", draft)

    def test_draft_carries_the_template_approval_banner_and_post_incident_checks(self) -> None:
        _, draft = self.convert(VIEW_HTML)
        template = TEMPLATE_PATH.read_text(encoding="utf-8")

        def section(heading: str) -> str:
            return template.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0].strip("\n")

        banner = "\n".join(line for line in section("Procedure").splitlines() if line.startswith(">"))
        self.assertTrue(slot_text(draft, "Procedure").startswith(banner + "\n"))
        self.assertEqual(section("Post-Incident"), slot_text(draft, "Post-Incident").strip("\n"))

    def test_an_unreadable_template_fails_without_writing_a_draft(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "page.html"
            output = Path(tmp) / "draft.md"
            source.write_text(VIEW_HTML, encoding="utf-8")
            stderr = io.StringIO()
            with patch.object(converter, "TEMPLATE", Path(tmp) / "absent.md"), patch.object(sys, "stderr", stderr):
                returncode = converter.main([str(source), "-o", str(output), "--service-id", "worker"])
            self.assertEqual(1, returncode)
            self.assertFalse(output.exists())
            self.assertIn("template", stderr.getvalue())

    def test_script_and_style_content_never_becomes_prose(self) -> None:
        for tag in ("script", "style"):
            with self.subTest(tag=tag):
                proc, draft = self.convert(
                    f'<h1>Recovery</h1><p>Visible before.</p><{tag}>var concealed = 1;</{tag}><p>Visible after.</p>'
                )
                self.assertIn("Visible before.", draft)
                self.assertIn("Visible after.", draft)
                self.assertNotIn("concealed", draft)
                self.assertIn("Unsupported media dropped: 1", proc.stdout)

    def test_table_cells_stay_separated_and_on_their_row(self) -> None:
        _, draft = self.convert(
            '<h1>Recovery</h1><h2>Procedure</h2><table>'
            '<tr><th>Symptom seen</th><th>Next action</th></tr>'
            '<tr><td><p>Queue depth growing</p></td><td><p>Page the</p><p>payments lead</p></td></tr>'
            '<tr><td></td><td>Only action<br>second line</td></tr></table>'
            '<p>After the table.</p><p>Second paragraph.</p>'
        )
        self.assertIn(
            "Symptom seen | Next action\n\nQueue depth growing | Page the payments lead\n\n"
            "| Only action second line\n\nAfter the table.\n\nSecond paragraph.",
            slot_text(draft, "Procedure"),
        )

    def test_reference_labels_preserve_text_and_destinations_as_literal_markdown(self) -> None:
        proc, draft = self.convert(
            '<p><a href="https://example.com/console?q=1&amp;b=2">'
            'Ops [primary] *console* _status_ `check` &lt;b&gt;</a> ordinary following text.</p>'
            '<img src="../diagram v1.png" alt="  plain&#9;diagram&#13;&#10;label  ">'
        )
        self.assertIn(
            r'[Ops \[primary\] \*console\* \_status\_ \`check\` \<b\>](<https://example.com/console?q=1&b=2>)'
            ' ordinary following text.',
            draft,
        )
        self.assertIn('[plain diagram label](<../diagram%20v1.png>)', draft)
        self.assertIn("Unusable link or image destinations: 0", proc.stdout)

    def test_unsupported_media_suppresses_descendants_and_resumes_afterward(self) -> None:
        # iframe is raw text: its first </iframe> closes it, so it cannot nest another iframe.
        for tag, child, count in (
            ("svg", "svg", 2), ("video", "video", 2), ("audio", "audio", 2),
            ("iframe", "div", 1), ("object", "object", 2),
        ):
            with self.subTest(tag=tag):
                proc, draft = self.convert(
                    f'<p>Visible before.</p><{tag}><{child}>nested-hidden</{child}>'
                    '<div><br><img src="hidden.png">fallback-hidden '
                    '<a href="https://example.com/hidden">link-hidden</a></div>'
                    '<ac:structured-macro><ac:parameter>macro-hidden</ac:parameter>'
                    f'</ac:structured-macro></{tag}><p>Visible after.</p>'
                )
                self.assertIn("Visible before.", draft)
                self.assertIn("Visible after.", draft)
                self.assertNotIn("hidden", draft)
                for output in (draft, proc.stdout):
                    self.assertIn(f"Unsupported media dropped: {count}", output)

    def test_void_and_self_closing_media_do_not_suppress_following_content(self) -> None:
        for media, count in (
            ("<embed>", 1), ("<embed/>", 1), ("<svg/>", 1), ("<video/>", 1),
            ("<svg><g/><text>hidden</text></svg>", 1),
            ("<video><embed><svg/><source>hidden</video>", 3),
        ):
            with self.subTest(media=media):
                proc, draft = self.convert(media + '<p>Retained afterward.</p>')
                self.assertIn("Retained afterward.", draft)
                self.assertNotIn("hidden", draft)
                self.assertIn(f"Unsupported media dropped: {count}", proc.stdout)

    def test_anchor_line_breaks_preserve_one_destination_without_link_bleed(self) -> None:
        _, draft = self.convert(
            '<p>Open <a href="https://example.com/recovery">recovery<br>'
            '<em>console</em><br/>guide</a> outside-first. '
            '<a href="#next">next<br>step</a> outside-second.</p><p>Following paragraph.</p>'
        )
        self.assertIn('[recovery console guide](<https://example.com/recovery>) outside-first.', draft)
        self.assertIn('[next step](<#next>) outside-second.', draft)
        self.assertIn("Following paragraph.", draft)
        self.assertEqual(1, draft.count("https://example.com/recovery"))

    def test_line_breaks_do_not_activate_an_unsafe_anchor_destination(self) -> None:
        proc, draft = self.convert(
            '<p><a href="javascript:alert(1)">unsafe<br>label</a> ordinary text.</p>'
        )
        self.assertIn("unsafe label ordinary text.", draft)
        self.assertNotIn("javascript:", draft)
        self.assertIn("Unusable link or image destinations: 1", proc.stdout)

    def test_rendered_links_and_image_references_survive_with_loss_accounting(self) -> None:
        proc, draft = self.convert(
            '<title>Recovery</title><h2>Procedure</h2><p>Open '
            '<a href="https://example.com/recovery">recovery <em>console</em></a>.</p>'
            '<img src="diagram.png" alt="failure isolation diagram">'
            '<iframe src="https://example.com/embed"></iframe>'
        )
        self.assertIn('[recovery console](<https://example.com/recovery>)', draft)
        self.assertIn('[failure isolation diagram](<diagram.png>)', draft)
        for output in (draft, proc.stdout):
            self.assertIn('Image attachments not copied: 1', output)
            self.assertIn('Unsupported media dropped: 1', output)

    def test_unsafe_link_destinations_are_reported_without_becoming_active_links(self) -> None:
        proc, draft = self.convert(
            '<title>Recovery</title><p><a href="javascript:alert(1)">console</a></p>'
            '<img src="data:text/html,unsafe" alt="diagram">'
        )
        self.assertIn('console', draft)
        self.assertIn('diagram', draft)
        self.assertNotIn('javascript:', draft)
        self.assertNotIn('data:text/html', draft)
        for output in (draft, proc.stdout):
            self.assertIn('Unusable link or image destinations: 2', output)

    def test_h1_supplies_the_title_when_the_export_has_no_title_element(self) -> None:
        _, draft = self.convert('<h1>Restart payments</h1><p>Read the runbook.</p>')
        self.assertIn('# Runbook: Restart payments', draft)
        self.assertEqual(frontmatter_fields(draft)['runbook_id'], 'restart-payments')


class ConfluenceImportPathTest(ConverterTest):
    """The documented import path: page JSON in, provenance kept, nothing silently lost or replaced."""

    PAGE_JSON = json.dumps({
        "id": "123",
        "title": "Restart the order router",
        "version": {"number": 7, "createdAt": "2026-09-01T10:00:00.000Z"},
        "body": {"view": {"value": "<h1>Symptoms</h1><p>Order queue depth keeps growing.</p>"
                                    "<h1>Steps</h1><ol><li>Check the router state.</li></ol>"}},
    })

    def test_provenance_values_stay_on_one_literal_line(self) -> None:
        page = json.loads(self.PAGE_JSON)
        page["version"] = {"number": "7\n## Note", "createdAt": "Monday\u2028[details](page)"}
        _, draft = self.convert(json.dumps(page), name="review`notes.json")
        entries = draft.split("**Import provenance**")[1].strip().splitlines()
        self.assertTrue(all(line.startswith("- ") for line in entries))
        self.assertIn("- Source file: ``review`notes.json``", entries)
        self.assertIn("- Source page version: `7 ## Note`", entries)
        self.assertIn("- Source page last modified: `Monday [details](page)`", entries)

    def test_page_json_supplies_title_version_and_keeps_every_h1_section(self) -> None:
        proc, draft = self.convert(self.PAGE_JSON, name="page.json")
        self.assertEqual("restart-the-order-router", frontmatter_fields(draft)["runbook_id"])
        self.assertIn("Order queue depth keeps growing.", slot_text(draft, "Trigger"))
        self.assertIn("Check the router state.", slot_text(draft, "Procedure"))
        self.assertIn("- Source page version: 7", draft)
        self.assertIn("- Source page last modified: 2026-09-01T10:00:00.000Z", draft)
        self.assertNotIn("warning", proc.stdout)

    def test_data_center_page_json_supplies_its_modified_date(self) -> None:
        page = json.loads(self.PAGE_JSON)
        page["version"] = {"number": 3, "when": "2025-11-02T08:30:00.000Z"}
        _, draft = self.convert(json.dumps(page), name="page.json")
        self.assertIn("- Source page version: 3", draft)
        self.assertIn("- Source page last modified: 2025-11-02T08:30:00.000Z", draft)

    def test_page_json_without_a_view_body_fails_without_a_draft(self) -> None:
        storage_only = json.dumps({"title": "Restart", "body": {"storage": {"value": "<p>x</p>"}}})
        proc, draft = run_converter(storage_only, name="page.json")
        self.assertEqual(1, proc.returncode)
        self.assertIn("body-format=view", proc.stderr)
        self.assertIsNone(draft)

    def test_html_without_version_leaves_visible_fill_in_lines(self) -> None:
        _, draft = self.convert(VIEW_HTML)
        self.assertIn("- Source page version: <fill in — page history>", draft)
        self.assertIn("- Source page last modified: <fill in — page history>", draft)

    def test_title_flag_keeps_a_bare_fragments_first_h1_as_a_section(self) -> None:
        fragment = "<h1>Symptoms</h1><p>Order queue depth keeps growing.</p>"
        _, draft = self.convert(fragment, "--title", "Restart the order router")
        self.assertEqual("restart-the-order-router", frontmatter_fields(draft)["runbook_id"])
        self.assertIn("Order queue depth keeps growing.", slot_text(draft, "Trigger"))

    def test_an_untitled_fragment_warns_instead_of_silently_naming_it_after_the_file(self) -> None:
        proc, _ = self.convert("<h2>Steps</h2><p>Check the router state.</p>")
        self.assertIn("no page title found", proc.stdout)
        self.assertIn("--title", proc.stdout)

    def test_existing_output_is_preserved_with_manual_merge_advice(self) -> None:
        history = "| 2026-02-18 | INC-8841 | 3 | steps 1-2 | — | PR #412 |\n"
        proc, draft = run_converter(self.PAGE_JSON, name="page.json", existing=history)
        self.assertEqual(1, proc.returncode)
        self.assertEqual(history, draft, "an existing runbook and its history must survive")
        self.assertIn("new path", proc.stderr)
        self.assertIn("merge by hand", proc.stderr)
        self.assertNotIn("--force", proc.stderr)

    def test_removed_force_option_cannot_replace_existing_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "page.json"
            output = Path(tmp) / "draft.md"
            history = "| 2026-02-18 | INC-8841 | 3 | steps 1-2 | — | PR #412 |\n"
            source.write_text(self.PAGE_JSON, encoding="utf-8")
            output.write_text(history, encoding="utf-8")
            stderr = io.StringIO()
            with patch.object(sys, "stderr", stderr), self.assertRaises(SystemExit) as exited:
                converter.main([str(source), "-o", str(output), "--service-id", "order-router", "--force"])
            self.assertEqual(2, exited.exception.code)
            self.assertEqual(history, output.read_text(encoding="utf-8"))
            self.assertIn("unrecognized arguments: --force", stderr.getvalue())

    def test_output_created_during_conversion_is_preserved(self) -> None:

        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "page.json"
            output = Path(tmp) / "draft.md"
            source.write_text(self.PAGE_JSON, encoding="utf-8")
            history = "Another writer's café runbook\r\n| INC-8841 | preserve history |\r\n".encode()
            real_convert = converter.convert

            def convert_with_competing_output(*args, **kwargs):
                result = real_convert(*args, **kwargs)
                self.assertFalse(output.exists())
                output.write_bytes(history)
                return result

            stdout, stderr = io.StringIO(), io.StringIO()
            with patch.object(converter, "convert", side_effect=convert_with_competing_output), \
                    patch.object(sys, "stdout", stdout), patch.object(sys, "stderr", stderr):
                returncode = converter.main([
                    str(source), "-o", str(output), "--service-id", "order-router",
                ])
            self.assertEqual(history, output.read_bytes(), "the competing runbook must survive byte-for-byte")
            self.assertEqual(1, returncode)
            self.assertIn("new path", stderr.getvalue())
            self.assertIn("merge by hand", stderr.getvalue())
            self.assertNotIn("--force", stderr.getvalue())
            self.assertNotIn("Draft written:", stdout.getvalue())

    def test_the_caller_can_date_the_conversion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "page.json"
            source.write_text(self.PAGE_JSON, encoding="utf-8")
            draft, _ = converter.convert(source, None, "order-router", "<team/role>",
                                         today=datetime.date(2026, 1, 2))
        self.assertIn("\n- Converted: 2026-01-02\n", draft)

    def test_report_prints_non_ascii_headings_on_a_legacy_stdout(self) -> None:
        # Captured stdout (an agent's Bash, CI, `> log`) can default to a legacy code page; the draft
        # is written before the report prints, so an encode error there left a draft and exit 1.
        html = "<h1>Recovery</h1><h2>⚠️ Rollback → safe path</h2><p>Undo the change.</p>"
        proc, _ = self.convert(html, process_encoding="ascii")
        self.assertIn("⚠️ Rollback → safe path", proc.stdout)

    def test_headings_match_word_starts_and_contacts_outrank_alerts(self) -> None:
        _, draft = self.convert(
            "<h1>Recovery</h1>"
            "<h2>Escalation process</h2><p>Page the trading lead.</p>"
            "<h2>Alert contacts</h2><p>Trading on-call rota.</p>"
            "<h2>Prefix conventions</h2><p>Queue names use the desk prefix.</p>",
        )
        escalation = slot_text(draft, "Escalation")
        self.assertIn("Page the trading lead.", escalation)
        self.assertIn("Trading on-call rota.", escalation)
        self.assertNotIn("desk prefix", slot_text(draft, "Procedure"))
        self.assertIn("desk prefix", draft.split("Imported content (unmapped)", 1)[1])


if __name__ == "__main__":
    unittest.main()
