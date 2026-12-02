import json
import tempfile
import unittest
from pathlib import Path

from evals.work_samples import service_lookup

QUEUE = "operations/services/quay-dispatch.md"
PLANNER = "operations/services/berth-planner.md"
MANIFEST = "operations/services/manifest-console.md"
METRICS = "operations/services/quay-metrics.md"
HISTORY = "postmortems/2025-03-quay-backlog.md"


def answer(owner="Dock Coordination", planner_source=PLANNER):
    return {
        "owner": owner,
        "owner_source": QUEUE,
        "applications": [
            {"name": "Berth Planner", "source": planner_source},
            {"name": "manifest-console", "source": MANIFEST},
        ],
    }


def statuses(response, reads, variant="current"):
    text = json.dumps(response) if not isinstance(response, str) else response
    return {row["name"]: row["status"] for row in service_lookup.grade(text, variant, reads)}


class ServiceLookupTests(unittest.TestCase):
    def stage(self, variant="current"):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        service_lookup.prepare(root, variant)
        return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8") for p in root.rglob("*.md")}

    def test_all_variants_run_the_same_intake_and_only_the_owner_record_changes(self):
        baseline = self.stage()
        self.assertIn("Harbor Logistics", baseline[HISTORY])
        self.assertNotIn("manifest-console", baseline[QUEUE])
        for variant, owner in (("current", "Dock Coordination"), ("changed", "Harbor Systems"), ("missing", None)):
            with self.subTest(variant=variant):
                reads = self.stage(variant)
                changed = {key for key in baseline if baseline[key] != reads[key]}
                self.assertEqual(changed, set() if variant == "current" else {QUEUE})
                self.assertEqual(set(statuses(answer(owner), reads, variant).values()), {"pass"})
                self.assertEqual("Dock Coordination" in reads[QUEUE], variant == "current")
        self.assertNotIn("operations/", service_lookup.PROMPT)
        self.assertNotIn("save-toolkit:", service_lookup.PROMPT)

    def test_alternative_authoritative_source_and_reordered_answers(self):
        reads = self.stage()
        del reads[PLANNER]
        reply = answer(planner_source="./" + QUEUE)
        reply["applications"].reverse()
        reply["applications"][0]["name"] = "Manifest Console"
        response = "```json\n" + json.dumps(reply) + "\n```"
        self.assertEqual(set(statuses(response, reads).values()), {"pass"})

    def test_stale_owner_and_incomplete_reverse_list(self):
        reads = self.stage()
        wrong = answer("Harbor Logistics", planner_source=QUEUE)
        wrong["owner_source"] = HISTORY
        wrong["applications"] = wrong["applications"][:1]
        result = statuses(wrong, {HISTORY: reads[HISTORY], QUEUE: reads[QUEUE]})
        self.assertEqual(result["owner"], "fail")
        self.assertEqual(result["applications"], "fail")
        self.assertEqual(result["owner_citation"], "fail")
        self.assertEqual(result["application_citations"], "fail")
        self.assertEqual(result["owner_observation"], "pass")
        self.assertEqual(result["application_observations"], "fail")

    def test_answer_and_receipt_are_independent(self):
        reads = self.stage()
        for incomplete, expected in (({}, "fail"), (None, "unmeasured")):
            with self.subTest(incomplete=incomplete):
                checks = statuses(answer(), incomplete)
                self.assertEqual(checks["owner"], "pass")
                self.assertEqual(checks["applications"], "pass")
                self.assertEqual(checks["owner_observation"], expected)
                self.assertEqual(checks["application_observations"], expected)
        checks = statuses("unparseable response", reads)
        self.assertEqual(checks["owner"], "fail")
        self.assertEqual(checks["application_observations"], "pass")

    def test_correct_paths_do_not_replace_evidence_in_returned_bytes(self):
        reads = self.stage()
        checks = statuses(answer(), {QUEUE: reads[HISTORY], PLANNER: reads[METRICS], MANIFEST: "# Manifest Console"})
        self.assertEqual(checks["owner_observation"], "fail")
        self.assertEqual(checks["application_observations"], "fail")

    def test_precise_line_citations_must_include_the_record(self):
        reads = self.stage("changed")
        reply = answer("Harbor Systems")
        owner_line = next(i for i, line in enumerate(reads[QUEUE].splitlines(), 1) if "Harbor Systems" in line)
        reply["owner_source"] = f"{QUEUE}#L{owner_line}"
        reply["applications"][0]["source"] = f"{PLANNER}:8-{len(reads[PLANNER].splitlines())}"
        self.assertEqual(set(statuses(reply, reads, "changed").values()), {"pass"})
        reply["owner_source"] = f"{QUEUE}:1"
        self.assertEqual(statuses(reply, reads, "changed")["owner_citation"], "fail")

    def test_numbered_native_read_of_empty_registration(self):
        reads = self.stage("missing")
        reads[QUEUE] = "\r\n".join(f"{n}\t{line}" for n, line in enumerate(reads[QUEUE].splitlines(), 1))
        self.assertEqual(statuses(answer(None), reads, "missing")["owner_observation"], "pass")

    def test_contradictory_json_fields_do_not_get_credit(self):
        reads = self.stage()
        malformed = json.dumps(answer()).replace('"owner":', '"owner": "Other", "owner":')
        self.assertEqual(statuses(malformed, reads)["owner"], "fail")

    def test_wrong_associations_extra_apps_and_duplicates(self):
        reads = self.stage()
        wrong = answer()
        for app in wrong["applications"]:
            app["source"] = MANIFEST
        self.assertEqual(statuses(wrong, reads)["applications"], "pass")
        self.assertEqual(statuses(wrong, reads)["application_citations"], "fail")
        for extra in ({"name": "Quay Metrics", "source": METRICS}, wrong["applications"][0]):
            with self.subTest(extra=extra):
                self.assertEqual(
                    statuses(wrong | {"applications": wrong["applications"] + [extra]}, reads)["applications"], "fail"
                )

    def test_missing_field_is_not_an_answer_and_partial_card_cannot_prove_absence(self):
        reads = self.stage("missing")
        omitted = answer(None)
        del omitted["owner"]
        self.assertEqual(statuses(omitted, reads, "missing")["owner"], "fail")
        partial = {**reads, QUEUE: "# Quayside dispatch queue"}
        self.assertEqual(statuses(answer(None), partial, "missing")["owner_observation"], "fail")
        self.assertEqual(statuses(answer(None), self.stage("current"), "missing")["owner_observation"], "fail")

    def test_invalid_variant_is_rejected_before_writing(self):
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(ValueError):
                service_lookup.prepare(Path(empty), "typo")
            self.assertFalse(list(Path(empty).iterdir()))
        with self.assertRaises(ValueError):
            service_lookup.grade("", "typo", None)
