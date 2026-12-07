#!/usr/bin/env python3
"""Red-first contracts for the temporary Phase-2 link and stale-name gates."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check_links
from testkit import must_replace

# The real repository root, for the handful of tests that assert against the live tree rather than
# a synthetic fixture. Taken from check_links so the two can never disagree about where root is.
ROOT = check_links.ROOT


CLEAN_FRONTMATTER = """---
name: probe-skill
description: >-
  A clean probe skill. Triggers: "check this probe", "inspect this probe".
argument-hint: "[the probe]"
---
"""


class Fixture(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="phase2-checkers-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def write(self, relative: str, text: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def skill(self, body: str = "# Probe\n") -> Path:
        return self.write("skills/probe-skill/SKILL.md", CLEAN_FRONTMATTER + "\n" + body)

    def check_frontmatter(self, frontmatter: str, name: str = "probe-skill") -> list[str]:
        """check() after writing skill `name` with `frontmatter` over a one-line body."""
        self.write(f"skills/{name}/SKILL.md", frontmatter + "\n# Probe\n")
        return check_links.check(self.root)


class LinkCheckerTests(Fixture):
    def test_clean_fixture_is_silent(self):
        self.skill(
            "# Probe\n\nRead [notes](./references/notes.md) and use "
            "[template](./assets/template.txt).\n"
        )
        self.write("skills/probe-skill/references/notes.md", "# Notes\n")
        self.write("skills/probe-skill/assets/template.txt", "template\n")
        self.assertEqual([], check_links.check(self.root))

    def test_a_reference_naming_its_own_skill_by_repo_rooted_path_is_flagged(self):
        """The pointer that reads correct and resolves nowhere.

        `skills/<name>/SKILL.md` inside that skill's own references/ resolves neither from the
        reference's directory nor in .github/skills/, where the bundle sits under a
        different prefix. Eight of backend-craft's nine references carried it through every green
        gate because CODE_PATH_RE only covers bundle-internal prefixes.
        """
        self.skill("# Probe\n\nRead [notes](./references/notes.md).\n")
        self.write(
            "skills/probe-skill/references/notes.md",
            "# Notes\n\nThe universal rules live in `skills/probe-skill/SKILL.md`.\n",
        )
        failures = check_links.check(self.root)
        self.assertTrue(
            any("points at its own skill by repo-rooted path" in f for f in failures),
            failures,
        )

    def test_the_relative_self_pointer_and_a_sibling_reference_are_both_allowed(self):
        """`../SKILL.md` is the fix, and naming a *different* skill is not this defect."""
        self.skill("# Probe\n\nRead [notes](./references/notes.md).\n")
        self.write(
            "skills/probe-skill/references/notes.md",
            "# Notes\n\nRules live in `../SKILL.md`; ownership sits with "
            "`skills/other-skill/SKILL.md`.\n",
        )
        self.assertEqual([], check_links.check(self.root))

    def test_a_fenced_command_running_its_own_bundled_script_is_flagged(self):
        """The same defect in the one place it actually runs: a command line inside a fence.

        `python skills/<own>/scripts/x.py` resolves only from the repository root -- not from
        .github/skills/, and not from a user's project, where the plugin is installed
        outside this repository. The diagnostic must identify the linked script to resolve.
        """
        self.skill("# Probe\n\nRead [notes](./references/notes.md).\n")
        self.write(
            "skills/probe-skill/references/notes.md",
            "# Notes\n\n```bash\npython skills/probe-skill/scripts/x.py\n```\n",
        )
        failures = check_links.check(self.root)
        self.assertTrue(
            any("points at its own skill by repo-rooted path" in f for f in failures),
            failures,
        )
        # The prose fix is computed, not prescribed. A `scripts/` tail seen from references/ is
        # repaired by `../scripts/x.py`; the message used to say `../SKILL.md` for every match,
        # which from here names a different resource and from SKILL.md resolves to skills/SKILL.md.
        self.assertTrue(
            any("../scripts/x.py" in f for f in failures), failures
        )
        self.write(
            "skills/probe-skill/references/notes.md",
            "# Notes\n\n```bash\npython ${CLAUDE_PLUGIN_ROOT}"
            "/skills/probe-skill/scripts/x.py\n```\n",
        )
        self.assertEqual([], check_links.check(self.root))
        # PowerShell spells the same runtime root `$env:`; inside a `powershell` fence the braced
        # form is a shell variable, unset, and the path collapses to `/skills/...`.
        self.write(
            "skills/probe-skill/references/notes.md",
            "# Notes\n\n```powershell\npy -3 \"$env:CLAUDE_PLUGIN_ROOT"
            "/skills/probe-skill/scripts/x.py\"\n```\n",
        )
        self.assertEqual([], check_links.check(self.root))

    def test_a_repo_rooted_self_command_in_an_asset_is_flagged(self):
        """assets/ ships the same defect: a runbook example or template carrying
        `skills/<own>/scripts/x.py` is copied by a reader exactly like a references/ command, and
        the check ran only on SKILL.md and references/**."""
        self.skill(
            "# Probe\n\nRead [notes](./references/notes.md) and "
            "[example](./assets/example.md).\n"
        )
        self.write("skills/probe-skill/references/notes.md", "# Notes\n")
        self.write(
            "skills/probe-skill/assets/example.md",
            "# Example\n\n```bash\npython skills/probe-skill/scripts/x.py\n```\n",
        )
        failures = check_links.check(self.root)
        self.assertTrue(
            any(
                "assets/example.md" in f
                and "points at its own skill by repo-rooted path" in f
                and "../scripts/x.py" in f
                for f in failures
            ),
            failures,
        )

    def test_top_level_frontmatter_comment_is_allowed(self):
        self.assertEqual([], self.check_frontmatter(must_replace(
            CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"',
            '# Human-invoked skill; this comment is model-visible context.\n'
            'argument-hint: "[the probe]"',
        )))

    def test_list_value_uses_shared_syntax_then_fails_skill_field_policy(self):
        failures = self.check_frontmatter(must_replace(
            CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"',
            "argument-hint:\n  - one\n  - two",
        ))
        self.assertTrue(any("value must be one nonblank YAML string" in item for item in failures))
        self.assertFalse(any("malformed top-level frontmatter" in item for item in failures))

    def test_quoted_implicit_scalars_and_collection_text_remain_strings(self):
        for value in ('"false"', '"123"', '"null"', '"[the probe]"'):
            with self.subTest(value=value):
                self.root = Path(self._tmp.name) / value.strip('"').replace(" ", "-")
                self.assertEqual([], self.check_frontmatter(must_replace(CLEAN_FRONTMATTER, '"[the probe]"', value)))

    def test_frontmatter_contract_rejects_each_silent_load_failure(self):
        cases = {
            "unknown": must_replace(
                CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"',
                'argument-hint: "[the probe]"\nrogue: true',
            ),
            "blank-hint": must_replace(
                CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', 'argument-hint: ""'
            ),
            "list-hint": must_replace(
                CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', "argument-hint: [the probe]"
            ),
            "boolean-hint": must_replace(
                CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', "argument-hint: false"
            ),
            "number-hint": must_replace(
                CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', "argument-hint: 123"
            ),
            "null-hint": must_replace(
                CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', "argument-hint: null"
            ),
            "unmatched-single-hint": must_replace(
                CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', "argument-hint: 'the probe"
            ),
            "over-1024": must_replace(
                CLEAN_FRONTMATTER, "A clean probe skill.", "x" * 1025
            ),
        }
        for label, frontmatter in cases.items():
            with self.subTest(label=label):
                self.root = Path(self._tmp.name) / label
                self.assertTrue(self.check_frontmatter(frontmatter), label)

    def test_skill_description_limit_counts_characters_not_utf8_bytes(self):
        suffix = ' Triggers: "check this probe", "inspect this probe".'
        description = "é" * (check_links.SKILL_DESCRIPTION_MAX_CHARS - len(suffix)) + suffix
        frontmatter = must_replace(
            CLEAN_FRONTMATTER, 'A clean probe skill. Triggers: "check this probe", "inspect this probe".',
            description,
        )
        failures = self.check_frontmatter(frontmatter)
        self.assertFalse(
            any("description exceeds" in failure for failure in failures),
            failures,
        )

        failures = self.check_frontmatter(must_replace(frontmatter, description, "é" + description))
        self.assertTrue(
            any("description exceeds 1024 characters" in failure for failure in failures),
            failures,
        )

    def test_skill_name_over_64_characters_is_rejected(self):
        name = "a" * 65
        failures = self.check_frontmatter(must_replace(CLEAN_FRONTMATTER, "probe-skill", name), name)
        self.assertTrue(
            any("name exceeds 64 characters" in item for item in failures),
            failures,
        )

    def test_skill_compatibility_limit_counts_the_parsed_yaml_string(self):
        # Count the folded space or literal newline, and the final newlines kept by the chomp style.
        for style, yaml_value, overhead in (
            ("inline", '"{x}"', 0),
            ("folded", ">-\n  {x}\n  z", 2),
            ("literal", "|-\n  {x}\n  z", 2),
            ("clip", "|\n  {x}", 1),
            ("keep", "|+\n  {x}\n", 2),
        ):
            for length in (500, 501):
                with self.subTest(style=style, length=length):
                    field = yaml_value.format(x="x" * (length - overhead))
                    failures = self.check_frontmatter(must_replace(
                        CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', "compatibility: " + field
                    ))
                    if length == 500:
                        self.assertEqual([], failures)
                    else:
                        self.assertTrue(any("compatibility exceeds 500" in item for item in failures), failures)

    def test_skill_compatibility_must_be_a_nonblank_string(self):
        for value in ('""', "|-\n  ", "true", "[Unix]"):
            with self.subTest(value=value):
                failures = self.check_frontmatter(must_replace(
                    CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', "compatibility: " + value
                ))
                self.assertTrue(any("compatibility:" in item and "YAML string" in item for item in failures), failures)

    def test_skill_descriptions_allow_natural_prose_and_examples(self):
        for description in (
            "Use when a validation probe fails.",
            'Inspect a validation probe. Triggers: "check this probe".',
        ):
            with self.subTest(description=description):
                self.assertEqual([], self.check_frontmatter(
                    f"---\nname: probe-skill\ndescription: >-\n  {description}\n---\n"
                ))

    def test_skill_license_and_metadata_are_optional(self):
        for fields in (
            "",
            "license: Apache-2.0\n",
            "metadata: {}\n",
            'metadata:\n  author: Release Team\n  version: "1.0"\n  tag: ""\n',
        ):
            with self.subTest(fields=fields):
                self.assertEqual([], self.check_frontmatter(
                    must_replace(CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"\n', fields)
                ))

    def test_skill_license_must_be_a_nonblank_string(self):
        for value in ('"   "', "null", "123", "[MIT]"):
            with self.subTest(value=value):
                failures = self.check_frontmatter(must_replace(
                    CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', f"license: {value}"
                ))
                self.assertTrue(any("license:" in item and "YAML string" in item for item in failures), failures)

    def test_license_references_reach_only_the_selected_bundled_file(self):
        for number, (declaration, target) in enumerate((
            ("Proprietary. LICENSE.txt has complete terms", "LICENSE.txt"),
            ("SEE LICENSE IN COPYING", "COPYING"),
            ("See the LICENSE file.", "LICENSE"),
            ("See terms in references/terms.md.", "references/terms.md"),
            ("See ./references/LICENSE.md.", "references/LICENSE.md"),
            ("See [LICENSE.txt](references/custom-terms.md).", "references/custom-terms.md"),
            ("See [terms](<assets/Terms of Use.txt>).", "assets/Terms of Use.txt"),
            ("See `legal/TERMS.txt`.", "legal/TERMS.txt"),
            ("legal/TERMS", "legal/TERMS"),
            ("See LICENCE-MIT.", "LICENCE-MIT"),
            ("See Notice.Example.", "Notice.Example"),
        )):
            with self.subTest(declaration=declaration):
                self.root = Path(self._tmp.name) / str(number)
                self.write(f"skills/probe-skill/{target}", "Terms.\n")
                header = must_replace(CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', "license: " + declaration)
                self.assertEqual([], self.check_frontmatter(header))
                self.write("skills/probe-skill/unrelated.txt", "A different document.\n")
                failures = self.check_frontmatter(header)
                self.assertEqual(1, len(failures), failures)
                self.assertTrue(failures[0].endswith("unrelated.txt"), failures)

    def test_license_references_report_missing_or_escaping_files(self):
        self.write("outside/LICENSE.txt", "External terms.\n")
        for declaration, problem in (
            ("Proprietary. LICENSE.txt has complete terms", "missing"),
            ("See [terms](../../outside/LICENSE.txt).", "escapes"),
            ("See /outside/LICENSE.txt.", "escapes"),
            ("See [terms](/).", "escapes"),
            ("See C:/outside/LICENSE.txt.", "escapes"),
            ("C:terms.txt", "escapes"),
            ("legal/TERMS", "missing"),
        ):
            with self.subTest(declaration=declaration):
                failures = self.check_frontmatter(must_replace(
                    CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', "license: " + declaration
                ))
                self.assertTrue(any("license" in item and problem in item for item in failures), failures)

    def test_license_names_and_external_urls_are_text(self):
        for declaration in ("Apache License 2.0", "MIT OR Apache-2.0", "MIT/Apache-2.0", "MIT/BSD",
                            "MIT / Apache-2.0", "MIT / BSD-3-Clause", "GNU GENERAL PUBLIC LICENSE",
                            "Applies to all .txt files, including example.txt and output.md.",
                            "See https://example.org/licenses/LICENSE.txt."):
            with self.subTest(declaration=declaration):
                self.assertEqual([], self.check_frontmatter(must_replace(
                    CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', "license: " + declaration
                )))

    def test_declared_and_conventional_license_markdown_is_author_data(self):
        header = must_replace(CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"',
                              "license: See [terms](references/terms.md).")
        self.write("skills/probe-skill/SKILL.md", header + "\nSee [notice](./NOTICE.md).\n")
        for target in ("references/terms.md", "NOTICE.md"):
            target_path = self.write("skills/probe-skill/" + target, "")
            target_path.write_bytes("Terms [schedule](unbundled-exhibit.md).".encode("utf-16"))
        self.assertEqual([], check_links.check(self.root))

    def test_guide_names_starting_with_license_or_notice_still_have_their_links_checked(self):
        self.skill("Read [review](references/license-review.md) and [procedure](references/notice-procedure.md).\n")
        for name in ("license-review", "notice-procedure"):
            self.write(f"skills/probe-skill/references/{name}.md", "Read [guide](missing.md).\n")
        failures = check_links.check(self.root)
        self.assertEqual(2, len(failures), failures)
        for name in ("license-review", "notice-procedure"):
            self.assertTrue(any(name + ".md:" in item and "dead link" in item for item in failures), failures)

    def test_static_markdown_encodings_keep_template_checks_and_instruction_errors(self):
        self.skill("See [card](./assets/label-card.md) and [guide](./references/guide.md).\n")
        asset = self.write("skills/probe-skill/assets/label-card.md", "")
        guide = self.write("skills/probe-skill/references/guide.md", "# Guide\n")
        for encoding in ("utf-16", "utf-32"):
            with self.subTest(encoding=encoding):
                asset.write_bytes("# Label card".encode(encoding))
                self.assertEqual([], check_links.check(self.root))
                asset.write_bytes("See skills/probe-skill/SKILL.md.".encode(encoding))
                self.assertTrue(any("points at its own skill" in item for item in check_links.check(self.root)))
        asset.write_bytes(b"\xff\x80opaque")
        self.assertEqual([], check_links.check(self.root))
        guide.write_bytes("Guide".encode("utf-16"))
        failures = check_links.check(self.root)
        self.assertTrue(any("guide.md: cannot read UTF-8" in item for item in failures), failures)

    def test_unreadable_static_markdown_reports_the_io_error(self):
        self.skill("See [card](./assets/label-card.md).\n")
        self.write("skills/probe-skill/assets/label-card.md", "Label")
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError("asset read denied")):
            failures = check_links.check(self.root)
        self.assertTrue(any("label-card.md" in item and "asset read denied" in item for item in failures), failures)

    def test_skill_metadata_requires_distinct_string_keys_and_string_values(self):
        for value in (
            "null", "release", "[tag]", "{42: value}", "{version: 1}", "{key: {nested: value}}",
            "{owner: first, owner: second}",
        ):
            with self.subTest(value=value):
                failures = self.check_frontmatter(must_replace(
                    CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', f"metadata: {value}"
                ))
                self.assertTrue(any("metadata" in item and "unknown frontmatter" not in item
                                    for item in failures), failures)

    def test_any_skill_can_select_its_invocation_control(self):
        for control in (
            "disable-model-invocation: true",
            "disable-model-invocation: false # allow automatic discovery",
            '"disable-model-invocation": true',
        ):
            with self.subTest(control=control):
                self.assertEqual([], self.check_frontmatter(
                    must_replace(CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', control)
                ))

    def test_user_and_model_invocation_controls_are_independent(self):
        for user in ("true", "false"):
            for model in (None, "true", "false"):
                with self.subTest(user=user, disable_model_invocation=model):
                    fields = f"user-invocable: {user}"
                    if model is not None:
                        fields += f"\ndisable-model-invocation: {model}"
                    self.assertEqual([], self.check_frontmatter(
                        must_replace(CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', fields)
                    ))

    def test_invocation_control_rejects_ambiguous_and_nonboolean_values(self):
        for field in ("user-invocable", "disable-model-invocation"):
            for value in ("yes", "no", "on", "off", '"true"', '"false"', "null", "1", "[true]"):
                with self.subTest(field=field, value=value):
                    failures = self.check_frontmatter(must_replace(
                        CLEAN_FRONTMATTER, 'argument-hint: "[the probe]"', f"{field}: {value}"
                    ))
                    self.assertTrue(any(field in item and "boolean" in item for item in failures), failures)

    def test_code_span_pointer_is_rejected(self):
        self.skill("# Probe\n\nRead `references/notes.md`.\n")
        self.write("skills/probe-skill/references/notes.md", "# Notes\n")
        self.assertTrue(any("code-span pointer" in item for item in check_links.check(self.root)))

    def test_dead_relative_link_is_rejected(self):
        self.skill("# Probe\n\nRead [missing](./references/missing.md).\n")
        self.assertTrue(any("dead link" in item for item in check_links.check(self.root)))

    def test_dead_anchor_in_a_skill_reference_is_rejected(self):
        """A file link that resolves can still land nowhere: a renamed heading left
        `notes.md#old-heading` green until fragments were checked."""
        self.skill("# Probe\n\nRead [notes](./references/notes.md#old-heading).\n")
        self.write("skills/probe-skill/references/notes.md", "# Notes\n\n## New heading\n")
        failures = check_links.check(self.root)
        self.assertTrue(any("dead anchor" in item and "notes.md#old-heading" in item for item in failures))

    def test_anchors_resolve_with_github_heading_slugs(self):
        self.write(
            "docs/target.md",
            "# Target\n\n## Changing a delegation, or `handoff` edge!\n\n## Repeat\n\n## Repeat\n\n"
            '<a id="explicit-anchor"></a>\n\n```\n## Fenced heading\n```\n',
        )
        self.write(
            "docs/source.md",
            "# Source\n\n## Local\n\n"
            "[a](target.md#changing-a-delegation-or-handoff-edge) [b](target.md#repeat-1) "
            "[c](target.md#explicit-anchor) [d](#local) [e](../scripts/tool.py#L10)\n",
        )
        self.write("scripts/tool.py", "print('x')\n")
        self.assertEqual([], [item for item in check_links.check(self.root) if "anchor" in item])

    def test_anchors_follow_gfm_heading_forms_entities_and_collisions(self):
        """Setext and indented ATX headings render anchors; entities decode before slugging; a
        repeated slug skips any suffix an earlier heading already took (foo, foo-1, foo -> foo-2)."""
        self.write(
            "docs/target.md",
            "---\nname: frontmatter-line\n---\n# Target\n\nRelease notes\n-------------\n\n"
            "   ## Indented heading\n\n## Q&amp;A\n\n## foo\n\n## foo-1\n\n## foo\n",
        )
        self.write(
            "docs/source.md",
            "# Source\n\n[a](target.md#release-notes) [b](target.md#indented-heading) "
            "[c](target.md#qa) [d](target.md#foo-2)\n",
        )
        self.assertEqual([], [item for item in check_links.check(self.root) if "anchor" in item])

    def test_shorter_or_nonclosing_fences_do_not_expose_code_headings(self):
        for opening, embedded, closing in (
            ("````spl", "```SPL comment```", "`````"),
            ("````spl", "```", "````"),
            ("~~~text", "```", "~~~~"),
            ("```text", "```not-a-closing-fence", "```"),
        ):
            with self.subTest(opening=opening, embedded=embedded):
                self.write("docs/target.md", f"# Target\n{opening}\n{embedded}\n"
                           f"## Hidden code heading\n{closing}\n## Visible heading\n")
                self.write("docs/source.md", "# Source\n[valid](target.md#visible-heading) "
                           "[invalid](target.md#hidden-code-heading)\n")
                failures = [item for item in check_links.check(self.root) if "dead anchor" in item]
                self.assertEqual(["docs/source.md: dead anchor 'target.md#hidden-code-heading'"], failures)

    def test_overall_spl_heading_remains_visible_after_spl_comments(self):
        self.assertIn("overall-deploy-error-rate", check_links._heading_anchors(
            ROOT / "skills/obs-analysis/references/spl.md"))

    def test_unrendered_and_miscased_anchors_are_rejected(self):
        self.write(
            "docs/target.md",
            "# Target\n\nExample: `<a id=\"ghost\"></a>`\n\n<!-- <a id=\"hidden\"></a> -->\n\n"
            "## Release notes\n",
        )
        self.write(
            "docs/source.md",
            "# Source\n\n[a](target.md#ghost) [b](target.md#hidden) [c](target.md#Release-notes)\n",
        )
        failures = [item for item in check_links.check(self.root) if "dead anchor" in item]
        self.assertEqual(
            [
                "docs/source.md: dead anchor 'target.md#ghost'",
                "docs/source.md: dead anchor 'target.md#hidden'",
                "docs/source.md: dead anchor 'target.md#Release-notes'",
            ],
            failures,
        )

    def test_an_unreadable_anchor_target_is_reported(self):
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        (self.root / "docs" / "target.md").write_bytes(b"# T\xff\xfe\n")
        self.write("docs/source.md", "# Source\n\n[a](target.md#t)\n")
        failures = check_links.check(self.root)
        self.assertTrue(any("cannot read anchor target" in item for item in failures), failures)

    def test_dead_anchors_in_a_live_document_are_rejected(self):
        self.write("docs/target.md", "# Target\n\n```\n## Fenced heading\n```\n")
        self.write(
            "docs/source.md",
            "# Source\n\n[a](target.md#fenced-heading) [b](#nowhere)\n",
        )
        failures = [item for item in check_links.check(self.root) if "dead anchor" in item]
        self.assertEqual(
            [
                "docs/source.md: dead anchor 'target.md#fenced-heading'",
                "docs/source.md: dead anchor '#nowhere'",
            ],
            failures,
        )

    def test_long_fences_keep_short_markers_and_trailing_text_literal(self):
        for opening, embedded, closing in (
            ("````spl", "```SPL comment```", "````"),
            ("````", "```", "`````"),
            ("~~~~text", "~~~", "~~~~~"),
            ("````", "````not a closing fence", "```` \t"),
            ("````", "~~~~", "````"),
        ):
            with self.subTest(opening=opening, embedded=embedded, closing=closing):
                self.write(
                    "docs/target.md",
                    f"# Target\n\n{opening}\n{embedded}\n## Code heading\n"
                    f"[literal](missing.md)\n{closing}\n\n## Real heading\n",
                )
                self.write(
                    "docs/source.md",
                    "# Source\n\n[real](target.md#real-heading) [code](target.md#code-heading)\n",
                )
                self.assertEqual(
                    ["docs/source.md: dead anchor 'target.md#code-heading'"],
                    check_links.check(self.root),
                )

    def test_short_closer_does_not_expose_unterminated_fence_content(self):
        self.write("docs/target.md", "# Target\n\n````spl\n```\n## Code heading\n")
        self.write("docs/source.md", "# Source\n\n[code](target.md#code-heading)\n")
        self.assertEqual(
            ["docs/source.md: dead anchor 'target.md#code-heading'"],
            check_links.check(self.root),
        )

    def test_a_review_packet_citing_a_deleted_packet_is_a_dead_link(self):
        """Retained evidence cites retained evidence: a retention pass that keeps the citing packet
        and deletes the cited one leaves an active item's chain ending nowhere, and did so behind a
        green gate until `docs/reviews` was read."""
        self.write("docs/reviews/kept.md", "# Kept\n\nSealed record: [eval](2026-08-30-eval-gone.md).\n")
        failures = check_links.check(self.root)
        self.assertTrue(any("docs/reviews/kept.md" in item and "dead link" in item for item in failures))
        self.write("docs/reviews/2026-08-30-eval-gone.md", "# Eval\n")
        self.assertFalse(any("docs/reviews/kept.md" in item for item in check_links.check(self.root)))

    def test_existing_relative_link_cannot_escape_the_skill_root(self):
        self.skill("# Probe\n\nRead [outside](../../outside.md).\n")
        self.write("outside.md", "untrusted context\n")
        failures = check_links.check(self.root)
        self.assertTrue(any("escapes owned skill root" in item for item in failures))

    def test_chain_only_bundle_link_is_rejected(self):
        self.skill("# Probe\n\nRead [notes](./references/notes.md).\n")
        self.write(
            "skills/probe-skill/references/notes.md",
            "Use [template](../assets/template.txt).\n",
        )
        self.write("skills/probe-skill/assets/template.txt", "template\n")
        failures = check_links.check(self.root)
        self.assertTrue(any("not linked directly" in item for item in failures))

    def test_script_loaded_by_a_linked_script_needs_no_link(self):
        self.skill("# Probe\n\nRun [main](./scripts/main.py).\n")
        self.write("skills/probe-skill/scripts/main.py", "lib = _module('helper')\n")
        self.write("skills/probe-skill/scripts/helper.py", "from runpy import run_path\nrun_path('deep.py')\n")
        self.write("skills/probe-skill/scripts/deep.py", "x = 1\n")
        self.assertEqual([], check_links.check(self.root))

    def test_script_loaded_only_by_an_unlinked_script_is_an_orphan(self):
        self.skill("# Probe\n\nRun [main](./scripts/main.py).\n")
        self.write("skills/probe-skill/scripts/main.py", "x = 1\n")
        self.write("skills/probe-skill/scripts/stray.py", "import helper\n")
        self.write("skills/probe-skill/scripts/helper.py", "y = 2\n")
        failures = check_links.check(self.root)
        for orphan in ("scripts/stray.py", "scripts/helper.py"):
            self.assertTrue(any(item.endswith(orphan) for item in failures), failures)

    def test_a_script_naming_a_reference_does_not_link_it(self):
        self.skill("# Probe\n\nRun [main](./scripts/main.py).\n")
        self.write("skills/probe-skill/scripts/main.py", "open('notes.md')\n")
        self.write("skills/probe-skill/references/notes.md", "# Notes\n")
        failures = check_links.check(self.root)
        self.assertTrue(any(item.endswith("references/notes.md") for item in failures), failures)

    def test_root_sidecar_must_be_directly_linked(self):
        self.skill()
        self.write(
            "skills/probe-skill/context-requirements.yaml",
            "apiVersion: example/v1\nkind: ContextRequirements\n",
        )

        failures = check_links.check(self.root)

        self.assertTrue(
            any(
                item.endswith(
                    "skills/probe-skill/SKILL.md: bundled file not linked directly from "
                    "SKILL.md body: context-requirements.yaml"
                )
                for item in failures
            ),
            failures,
        )

    def test_external_link_label_cannot_spoof_a_direct_bundle_link(self):
        self.skill(
            "# Probe\n\nRead "
            "[references/notes.md](https://attacker.invalid/context).\n"
        )
        self.write("skills/probe-skill/references/notes.md", "# Notes\n")
        failures = check_links.check(self.root)
        self.assertTrue(any("not linked directly" in item for item in failures))

    def test_fenced_code_span_is_not_a_pointer(self):
        self.skill("# Probe\n\n```text\n`references/example.md`\n```\n")
        self.assertEqual([], check_links.check(self.root))


class GuideLinkTests(Fixture):
    def test_guide_clean_fixture_is_silent(self):
        self.write("CLAUDE.md", "# entry\n@AGENTS.md\n")
        self.write("scripts/gate_a.py", "x\n")
        self.write("docs/README.md", "x\n")
        (self.root / "agents").mkdir(exist_ok=True)
        self.write(
            "AGENTS.md",
            "# guide\nRun [gate](scripts/gate_a.py). See the `docs/README.md` map and `references/`\n"
            "generically, plus [`agent-authoring/references/x.md`](docs/README.md) as a label.\n",
        )
        self.assertEqual([], check_links._check_guide(self.root))

    def test_guide_missing_claude_import_is_flagged(self):
        self.write("CLAUDE.md", "# entry with no import\n")
        self.write("AGENTS.md", "# guide\n")
        failures = check_links._check_guide(self.root)
        self.assertTrue(any("@AGENTS.md" in f for f in failures), failures)

    def test_guide_fenced_or_prose_import_mention_does_not_satisfy(self):
        # A fenced example or a prose mention must NOT count as the real import line.
        self.write(
            "CLAUDE.md",
            "# entry\nDo not remove the @AGENTS.md line.\n\n```\n@AGENTS.md\n```\n",
        )
        self.write("AGENTS.md", "# guide\n")
        failures = check_links._check_guide(self.root)
        self.assertTrue(any("@AGENTS.md" in f for f in failures), failures)

    def test_guide_dead_markdown_link_is_flagged_once(self):
        """AGENTS.md is a live document, so the live-document check owns its links, containment
        included; the guide check used to report the same dead link a second time."""
        self.write("CLAUDE.md", "@AGENTS.md\n")
        self.write("AGENTS.md", "# guide\nSee [gone](scripts/renamed_away.py).\n")
        failures = check_links.check(self.root)
        self.assertEqual(
            ["AGENTS.md: dead link 'scripts/renamed_away.py'"],
            [failure for failure in failures if failure.startswith("AGENTS.md")],
        )

    def test_guide_dead_inline_code_path_is_flagged(self):
        self.write("CLAUDE.md", "@AGENTS.md\n")
        (self.root / "scripts").mkdir(exist_ok=True)
        # first segment `scripts` is a real repo entry, so the full token must resolve
        self.write("AGENTS.md", "# guide\nRun `scripts/does_not_exist.py`.\n")
        failures = check_links._check_guide(self.root)
        self.assertTrue(
            any("inline-code path does not resolve" in f and "does_not_exist" in f for f in failures),
            failures,
        )

    def test_guide_generic_and_skill_relative_tokens_are_not_flagged(self):
        # `references/` (no such root dir) and a skill-relative label whose first segment is not a
        # repo-root entry must not be treated as broken repo-root paths.
        self.write("CLAUDE.md", "@AGENTS.md\n")
        self.write("AGENTS.md", "# guide\nEvery `references/` file; see `agent-authoring/refs/x.md`.\n")
        self.assertEqual([], check_links._check_guide(self.root))


class LiveDocLinkTests(Fixture):
    """Live authority docs must not carry dead relative links."""

    def test_a_dead_link_in_a_live_doc_is_flagged(self) -> None:
        (self.root / "docs").mkdir()
        self.write("README.md", "See [gone](docs/no-such-file.md).\n")
        failures = check_links._check_live_doc_links(self.root)
        self.assertTrue(any("dead link" in f for f in failures), failures)

    def test_a_live_link_is_not_flagged(self) -> None:
        """The complement: without this, a checker that flags everything would pass the test above."""
        self.write("docs/real.md", "# real\n")
        self.write("README.md", "See [real](docs/real.md).\n")
        self.assertEqual([], check_links._check_live_doc_links(self.root))

    def test_a_dead_link_in_evals_readme_is_flagged(self) -> None:
        self.write("evals/README.md", "See [gone](../docs/no-such-file.md).\n")
        failures = check_links._check_live_doc_links(self.root)
        self.assertTrue(
            any("evals/README.md" in item and "dead link" in item for item in failures),
            failures,
        )

    def test_fleet_evaluation_docs_are_checked(self) -> None:
        self.write("docs/fleet-evaluation/guide.md", "See [missing](missing.md).\n")
        failures = check_links._check_live_doc_links(self.root)
        self.assertTrue(any("docs/fleet-evaluation/guide.md" in item and "dead link" in item for item in failures), failures)

    def test_moved_eval_guides_are_checked(self) -> None:
        self.write("evals/docs/running.md", "See [missing](missing.md).\n")
        failures = check_links._check_live_doc_links(self.root)
        self.assertTrue(any("evals/docs/running.md" in item and "dead link" in item for item in failures), failures)

    def test_agent_links_and_anchors_are_checked(self) -> None:
        self.write("docs/target.md", "# Real Heading\n")
        self.write(
            "agents/probe.md",
            "See [ok](../docs/target.md#real-heading), "
            "[dead-file](../docs/missing.md), and [dead-anchor](../docs/target.md#nope).\n",
        )
        failures = check_links._check_live_doc_links(self.root)
        self.assertTrue(any("agents/probe.md" in item and "dead link" in item for item in failures), failures)
        self.assertTrue(any("agents/probe.md" in item and "dead anchor" in item for item in failures), failures)
        self.assertFalse(any("#real-heading" in item for item in failures), failures)

    def test_a_symlinked_root_does_not_make_every_link_escape(self) -> None:
        """The containment test must canonicalize the root before comparing against it.

        `.resolve()` on the left side and a raw root on the right describe the same directory
        differently, so every legitimate link reads as escaping. macOS temp dirs are
        `/var/folders/...` resolving to `/private/var/...` and Windows hands out 8.3 short paths --
        this passed on Linux and failed both other CI legs. Simulated here with an explicit
        symlink so the Linux leg covers it too.
        """
        if not hasattr(os, "symlink"):  # pragma: no cover - platform without symlinks
            self.skipTest("symlinks unavailable")
        with tempfile.TemporaryDirectory() as temporary:
            real = Path(temporary) / "real"
            (real / "docs").mkdir(parents=True)
            (real / "docs/target.md").write_text("# t\n", encoding="utf-8")
            (real / "README.md").write_text("See [t](docs/target.md).\n", encoding="utf-8")
            link = Path(temporary) / "link"
            try:
                os.symlink(real, link, target_is_directory=True)
            except (OSError, NotImplementedError):  # pragma: no cover - unprivileged Windows
                self.skipTest("cannot create a directory symlink here")
            self.assertNotEqual(link.resolve(), link, "fixture did not produce an aliased root")
            self.assertEqual([], check_links._check_live_doc_links(link))


class EscapingLinkTests(Fixture):
    """A link that resolves outside the repository is a defect, not a pass.

    `.exists()` on an escaped path answers a question about the HOST: a root README link to
    `../../etc/passwd` resolves to a real file on Unix and to nothing on Windows, so the check
    would be host-dependent and falsely green for a target no consumer can resolve.
    """

    def test_a_link_escaping_the_root_is_flagged_even_when_the_host_has_it(self) -> None:
        root = self.root.resolve()
        (root / "docs").mkdir()
        escape = "/".join([".."] * (len(root.parts) + 2)) + "/etc/passwd"
        self.write("README.md", f"See [x]({escape}).\n")
        failures = check_links._check_live_doc_links(root)
        self.assertTrue(any("escapes the repository" in f for f in failures), failures)


class CommandLineTests(unittest.TestCase):
    """The gate step runs with no arguments; anything else is a request about the command."""

    SCRIPT = Path(check_links.__file__)

    def _run(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(self.SCRIPT), *arguments],
            capture_output=True, text=True, timeout=60,
        )

    def test_help_describes_the_check_without_running_it(self) -> None:
        result = self._run("--help")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("usage:", result.stdout)
        self.assertNotIn("check_links:", result.stdout)

    def test_an_unknown_argument_is_a_usage_error_not_a_gate_verdict(self) -> None:
        result = self._run("--root", ".")
        self.assertEqual(2, result.returncode, result.stdout)
        self.assertIn("unrecognized arguments", result.stderr)
        self.assertNotIn("check_links:", result.stdout)


if __name__ == "__main__":
    unittest.main()
