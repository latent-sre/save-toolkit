#!/usr/bin/env python3
"""Offline tests for Grafana hygiene, including its stdlib-only CLI fallback.

Fixture-first on purpose. A suite that only asserted "a known-bad dashboard produces violations"
would still pass if a rule were mutated into always-fire, and one that only asserted "a good
dashboard is clean" would pass if every rule were deleted. So each rule is exercised twice: once
against a model that satisfies it (must NOT fire) and once against the same model with a single
field changed (must fire, and fire that rule specifically).
"""
from __future__ import annotations

import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from testkit import load_path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "skills" / "grafana" / "scripts" / "dashboard_hygiene.py"

hygiene = load_path(MODULE, "dashboard_hygiene")


@contextmanager
def dashboard_input(content: str | None) -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "d.json"
        if content is not None:
            path.write_text(content, encoding="utf-8")
        yield path


def invoke_cli(content: str | None, *options: str) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with dashboard_input(content) as path, redirect_stdout(stdout), redirect_stderr(stderr):
        code = hygiene.main([str(path), *options])
    return code, stdout.getvalue(), stderr.getvalue()


def isolated_cli(content: str, *options: str) -> subprocess.CompletedProcess[str]:
    with dashboard_input(content) as path:
        return subprocess.run(
            [sys.executable, "-I", "-S", str(MODULE), str(path), *options],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )


def clean_model() -> dict:
    """A dashboard that satisfies every rule this checker knows."""
    return {
        "title": "Checkout / Health",
        "uid": "checkout-health",
        "tags": ["platform", "checkout"],
        "templating": {"list": [
            {"name": "datasource", "type": "datasource", "query": "prometheus"},
            {"name": "job", "type": "query", "multi": True, "includeAll": True, "allValue": ".+"},
        ]},
        "panels": [{
            "id": 1,
            "type": "timeseries",
            "title": "Is checkout error ratio breaching target?",
            "description": "5xx over all requests, SLO 99.9%.",
            "datasource": {"type": "prometheus", "uid": "${datasource}"},
            "fieldConfig": {"defaults": {"unit": "percentunit", "noValue": "no data"}},
            "targets": [{
                "refId": "A",
                "expr": 'sum(rate(http_requests_total{job=~"$job"}[$__rate_interval]))',
            }],
        }],
    }


def v2_model(*, wrapped: bool = False) -> dict:
    """The clean fixture in the V2 (v2beta1/v2) shape: one grid item in a row, typed per-query sources."""
    classic = clean_model()
    panel = classic["panels"][0]
    query = {"kind": "PanelQuery", "spec": {"refId": "A", "hidden": False, "query": {
        "kind": "DataQuery", "group": "prometheus", "version": "v0", "datasource": {"name": "${datasource}"},
        "spec": {"expr": panel["targets"][0]["expr"]}}}}
    spec = {
        "title": classic["title"], "tags": classic["tags"], "cursorSync": "Off", "preload": False, "links": [],
        "annotations": [], "timeSettings": {"from": "now-6h", "to": "now"},
        "variables": [
            {"kind": "DatasourceVariable", "spec": {"name": "datasource", "pluginId": "prometheus"}},
            {"kind": "QueryVariable", "spec": {"name": "job", "multi": True, "includeAll": True, "allValue": ".+",
                                               "query": {"kind": "DataQuery", "group": "prometheus", "version": "v0",
                                                         "spec": {"query": "label_values(job)"}}}},
        ],
        "elements": {"panel-1": {"kind": "Panel", "spec": {
            "id": 1, "title": panel["title"], "description": panel["description"], "links": [],
            "data": {"kind": "QueryGroup", "spec": {"queries": [query], "transformations": [], "queryOptions": {}}},
            "vizConfig": {"kind": "VizConfig", "group": "timeseries", "version": "13.3.0",
                          "spec": {"options": {}, "fieldConfig": {"defaults": panel["fieldConfig"]["defaults"], "overrides": []}}},
        }}},
        "layout": {"kind": "RowsLayout", "spec": {"rows": [{"kind": "RowsLayoutRow", "spec": {
            "title": "Errors", "layout": {"kind": "GridLayout", "spec": {"items": [{"kind": "GridLayoutItem", "spec": {
                "x": 0, "y": 0, "width": 24, "height": 8, "element": {"kind": "ElementReference", "name": "panel-1"}}}]}}}}]}},
    }
    if wrapped:
        return {"apiVersion": "dashboard.grafana.app/v2", "kind": "Dashboard",
                "metadata": {"name": classic["uid"], "namespace": "default"}, "spec": spec}
    return spec


def clean_model_with(path: tuple, value: object) -> dict:
    """The clean fixture with the value at `path`, a sequence of keys and list indexes, replaced."""
    model = clean_model()
    parent = model
    for key in path[:-1]:
        parent = parent[key]
    parent[path[-1]] = value
    return model


def rules_fired(model: dict) -> set[str]:
    return {rule for rule, _where, _detail in hygiene.check(model)}


class CleanModelTest(unittest.TestCase):
    def test_the_clean_fixture_fires_nothing(self) -> None:
        # If this ever fails, every mutation test below is measuring the wrong baseline.
        self.assertEqual(set(), rules_fired(clean_model()))


class RuleMutationTest(unittest.TestCase):
    """One mutation per rule. Each must fire ITS OWN rule, proving the rule discriminates."""

    def _mutate(self, mutate) -> set[str]:
        model = clean_model()
        mutate(model)
        return rules_fired(model)

    def test_missing_title(self) -> None:
        self.assertIn("panel-title", self._mutate(lambda m: m["panels"][0].update(title="  ")))

    def test_missing_description(self) -> None:
        self.assertIn("panel-description", self._mutate(lambda m: m["panels"][0].pop("description")))

    def test_missing_unit_on_a_unit_bearing_panel(self) -> None:
        fired = self._mutate(lambda m: m["panels"][0]["fieldConfig"]["defaults"].pop("unit"))
        self.assertIn("panel-units", fired)

    def test_a_text_panel_is_not_asked_for_a_query_or_a_no_value(self) -> None:
        # Shipped defect: the documentation Text panel this skill tells authors to add was reported
        # for having no target and no "No value", so the mandatory pre-write check failed on a
        # correct dashboard.
        model = clean_model()
        model["panels"] = [{
            "id": 9, "type": "text", "title": "About this dashboard",
            "description": "purpose, links, and how to read it",
            "options": {"content": "# Purpose"}, "fieldConfig": {"defaults": {}},
        }]
        fired = rules_fired(model)
        self.assertNotIn("panel-no-targets", fired)
        self.assertNotIn("panel-no-value", fired)
        self.assertNotIn("panel-units", fired)

    def test_a_querying_panel_is_still_asked_for_a_target(self) -> None:
        # The exemption must be scoped to non-querying types, not a hole for every panel.
        self.assertIn("panel-no-targets", self._mutate(lambda m: m["panels"][0].update(targets=[])))

    def test_missing_no_value(self) -> None:
        fired = self._mutate(lambda m: m["panels"][0]["fieldConfig"]["defaults"].pop("noValue"))
        self.assertIn("panel-no-value", fired)

    def test_each_datasource_reference_is_judged_for_portability(self) -> None:
        for path, datasource, fires in (
            (("panels", 0, "datasource"), {"type": "prometheus", "uid": "P1234567890ABCD"}, True),
            (("panels", 0, "datasource"), {"type": "prometheus", "uid": "[[datasource]]"}, False),
            # Shipped defect: only panel.datasource was inspected. Grafana uses the target's override
            # when present, so a panel reading ${datasource} with one hard-coded target broke on move
            # while reporting clean.
            (("panels", 0, "targets", 0, "datasource"), {"type": "prometheus", "uid": "P1234567890ABCD"}, True),
            (("panels", 0, "targets", 0, "datasource"), {"type": "prometheus", "uid": "${datasource}"}, False),
            (("panels", 0, "datasource"), {"type": "datasource", "uid": "-- Grafana --"}, False),
        ):
            with self.subTest(path=path, datasource=datasource):
                fired = rules_fired(clean_model_with(path, datasource))
                self.assertEqual(fires, "panel-datasource" in fired, fired)

    def test_mixed_backends_use_independent_typed_variables(self) -> None:
        model = clean_model()
        model["templating"]["list"] = [
            {"name": "metrics_source", "type": "datasource", "query": "prometheus"},
            {"name": "logs_source", "type": "datasource", "query": "splunk"},
        ]
        logs = copy.deepcopy(model["panels"][0])
        model["panels"].append(logs)
        for panel, plugin, variable, query in (
            (model["panels"][0], "prometheus", "metrics_source", "rate(app_requests_total[$__rate_interval])"),
            (logs, "splunk", "logs_source", "index=app | stats count"),
        ):
            source = {"type": plugin, "uid": "${" + variable + "}"}
            panel["datasource"] = source
            panel["targets"] = [{"refId": "A", "datasource": source, "query": query}]
        logs.update(id=2, title="Request log evidence")
        self.assertEqual([], hygiene.check(model))

        # A target override still breaks portability even when other sources are variable-backed.
        logs["targets"][0]["datasource"] = {"type": "splunk", "uid": "literal-uid"}
        self.assertIn("panel-datasource", rules_fired(model))

    def test_promql_rules_judge_each_rate_call_and_counter(self) -> None:
        # The clean fixture's own counter, inside a rate call, is test_the_clean_fixture_fires_nothing's.
        for expr, rule, fires in (
            ("sum(rate(http_requests_total[5m]))", "target-rate-interval", True),
            # $__interval is the exact mistake the rule exists to catch; it must not satisfy it.
            ("sum(rate(x_total[$__interval]))", "target-rate-interval", True),
            ("rate(x_total[${__rate_interval}])", "target-rate-interval", False),
            ("irate(x_total[ ${__rate_interval} ])", "target-rate-interval", False),
            ("rate(x_total[$__rate_interval_bad])", "target-rate-interval", True),
            ("rate(x_total[${__range}])", "target-rate-interval", True),
            # Shipped defect: the rule asked whether $__rate_interval appeared ANYWHERE in the
            # expression, so a compound query passed on the strength of its first call.
            ("rate(a_total[$__rate_interval]) + rate(b_total[5m])", "target-rate-interval", True),
            ("rate(a_total[$__rate_interval]) + rate(b_total[$__rate_interval])", "target-rate-interval", False),
            # increase over the selected range keeps its total semantics; rate over it does not.
            ("sum(increase(http_requests_total[$__range]))", "target-rate-interval", False),
            ("rate(http_requests_total[$__range])", "target-rate-interval", True),
            # Brackets inside a label regex are not range selectors.
            ('increase(network_bytes_total{device!~"nic[0-9]+"}[$__range])', "target-rate-interval", False),
            ('rate(network_bytes_total{device!~"nic[0-9]+"}[5m])', "target-rate-interval", True),
            # Quoted query text can neither hide nor invent a rate call.
            ('rate(http_requests_total{label="foo) [$__rate_interval]"}[5m])', "target-rate-interval", True),
            ('up{label="rate(fake_total[5m])"}', "target-rate-interval", False),
            ('up{label="rate(fake_total[5m])"}', "target-counter-agg", False),
            ("http_requests_total", "target-counter-agg", True),
            ("job:http_requests_total:rate5m", "target-counter-agg", False),
            ('up{source_total="web"}', "target-counter-agg", False),
            ('sum by (source_total) (up) + on (region_total) other', "target-counter-agg", False),
            ('sum without (source_total) (requests_total{source_total="web"})', "target-counter-agg", True),
            ('job:http_requests_total:rate5m + other_total', "target-counter-agg", True),
            # Shipped defect: scope was inferred by counting parentheses before the metric, so the
            # already-closed rate call earlier in the expression made this counter look rated.
            ("sum(rate(a_total[$__rate_interval])) / sum(b_total)", "target-counter-agg", True),
            ("rate(a_total[$__rate_interval]) + sum(b_total)", "target-counter-agg", True),
        ):
            with self.subTest(expr=expr, rule=rule):
                fired = rules_fired(clean_model_with(("panels", 0, "targets", 0, "expr"), expr))
                self.assertEqual(fires, rule in fired, fired)

    def test_include_all_without_custom_all_value(self) -> None:
        fired = self._mutate(lambda m: m["templating"]["list"][1].update(allValue=""))
        self.assertIn("template-all-value", fired)

    def test_variable_without_include_all_is_not_flagged(self) -> None:
        def mutate(m):
            m["templating"]["list"][1]["includeAll"] = False
            m["templating"]["list"][1]["allValue"] = ""
        self.assertNotIn("template-all-value", self._mutate(mutate))

    def test_missing_tags(self) -> None:
        self.assertIn("dashboard-tags", self._mutate(lambda m: m.update(tags=[])))


class StructureTest(unittest.TestCase):
    def test_logql_rate_is_not_checked_as_promql(self) -> None:
        model = clean_model()
        panel = model['panels'][0]
        panel['datasource'] = {'type': 'loki', 'uid': '${logs_source}'}
        panel['targets'][0]['expr'] = 'sum(rate({service_name="checkout"}[$__interval]))'
        self.assertNotIn('target-rate-interval', rules_fired(model))

    def test_target_datasource_type_overrides_panel_type(self) -> None:
        model = clean_model()
        target = model['panels'][0]['targets'][0]
        target['datasource'] = {'type': 'loki', 'uid': '${logs_source}'}
        target['expr'] = 'rate({service_name="checkout"}[$__interval])'
        self.assertNotIn('target-rate-interval', rules_fired(model))
        model['panels'][0]['datasource'] = {'type': 'loki', 'uid': '${logs_source}'}
        target['datasource'] = {'type': 'prometheus', 'uid': '${metrics_source}'}
        target['expr'] = 'rate(http_requests_total[$__interval])'
        self.assertIn('target-rate-interval', rules_fired(model))

    def test_panels_inside_a_collapsed_row_are_checked(self) -> None:
        # A row's children are the easiest panels to forget; the walker must descend.
        model = clean_model()
        hidden = copy.deepcopy(model["panels"][0])
        hidden["id"] = 2
        hidden.pop("description")
        model["panels"] = [{"type": "row", "title": "Drill-down", "panels": [hidden]}]
        self.assertIn("panel-description", rules_fired(model))

    def test_row_panels_are_not_themselves_checked(self) -> None:
        # A row has no unit, description, or targets and must not be reported for lacking them.
        # Written flat on purpose: the previous form was `fired - {a} & {b, c}`, which is correct
        # (binary `-` binds tighter than `&`) and was proven to fail under mutation, but a reviewer
        # read it as vacuous. An assertion whose correctness needs a precedence argument is a bad
        # assertion even when it works.
        model = clean_model()
        model["panels"] = [{"type": "row", "title": "R", "panels": []}]
        fired = rules_fired(model)
        self.assertNotIn("panel-units", fired)
        self.assertNotIn("panel-no-targets", fired)
        self.assertNotIn("panel-description", fired)

    def test_only_reused_panel_ids_trigger_review(self) -> None:
        model = clean_model()
        panel = model["panels"][0]
        model["panels"].extend([{**panel, "id": 2}, {**panel, "id": None}, {**panel, "id": None}])
        self.assertEqual(set(), rules_fired(model))
        model["panels"][1]["id"] = panel["id"]
        self.assertEqual({"duplicate-panel-id"}, rules_fired(model))

    def test_check_refuses_panels_it_cannot_traverse(self) -> None:
        # check() descends through the walk validation uses, so a caller that skips validation gets
        # the same located refusal for a panel container, panel or type it cannot traverse, not a
        # crash or findings computed over that panel. Fields inside a panel remain validation's job.
        for panels, message in (
            ([None], r"\$\.panels\[0\] must be an object"),
            ([{"type": 5, "title": "x"}], r"\$\.panels\[0\]\.type must be a string"),
            ({"title": "x"}, r"\$\.panels must be an array"),
            ([{"type": "row", "panels": [[]]}], r"\$\.panels\[0\]\.panels\[0\] must be an object"),
        ):
            with self.subTest(panels=panels), self.assertRaisesRegex(hygiene.InputShapeError, message):
                hygiene.check({"panels": panels, "tags": ["t"]})

    def test_wrappers_are_located_and_a_bare_model_passes_through(self) -> None:
        for model, expected_path in (
            ({"apiVersion": "dashboard.grafana.app/v1", "kind": "Dashboard",
              "metadata": {"name": "x"}, "spec": clean_model()}, "$.spec"),
            ({"meta": {"provisioned": False}, "dashboard": clean_model()}, "$.dashboard"),
            (clean_model(), "$"),
        ):
            with self.subTest(keys=sorted(model)):
                spec, path = hygiene.locate_spec(model)
                self.assertEqual(clean_model(), spec)
                self.assertEqual(expected_path, path)

    def test_malformed_shapes_report_the_field_and_required_type(self) -> None:
        cases = [(value, "$", "an object") for value in (None, ["panels"], [])]
        for key, discriminator in (("spec", {"apiVersion": "dashboard.grafana.app/v1"}),
                                   ("dashboard", {"meta": {}})):
            for value in (None, [], "not an object"):
                cases.append(({**discriminator, key: value}, f"$.{key}", "an object"))
            cases.append(({**discriminator, key: {"panels": [None]}}, f"$.{key}.panels[0]", "an object"))
        for path, value, required in (
            (("panels",), {}, "an array"),
            (("panels",), "not an array", "an array"),
            (("panels", 0), None, "an object"),
            (("panels", 0), [], "an object"),
            (("panels", 0, "type"), [], "a string"),
            (("panels", 0, "title"), 12, "a string"),
            (("panels", 0, "description"), {}, "a string"),
            (("panels", 0, "fieldConfig"), [], "an object"),
            (("panels", 0, "fieldConfig", "defaults"), [], "an object"),
            (("panels", 0, "targets"), {}, "an array"),
            (("panels", 0, "targets", 0), None, "an object"),
            (("panels", 0, "targets", 0), "not an object", "an object"),
            (("templating",), [], "an object"),
            (("templating", "list"), {}, "an array"),
            (("templating", "list", 0), None, "an object"),
            (("templating", "list", 1, "allValue"), 12, "a string"),
        ):
            location = "$" + "".join(f"[{key}]" if isinstance(key, int) else "." + key for key in path)
            cases.append((clean_model_with(path, value), location, required))
        for children, location, required in (({}, "$.panels[0].panels", "an array"),
                                             ([None], "$.panels[0].panels[0]", "an object")):
            cases.append(({"panels": [{"type": "row", "panels": children}], "tags": ["ok"]}, location, required))
        for model, location, required in cases:
            with self.subTest(model=model, location=location):
                with self.assertRaises(hygiene.InputShapeError) as error:
                    spec, root_path = hygiene.locate_spec(model)
                    hygiene.validate_shape(spec, root_path)
                self.assertEqual(f"{location} must be {required}", str(error.exception))


class PromqlAnalysisTest(unittest.TestCase):
    def _inspect(self, expression):
        model = clean_model_with(("panels", 0, "targets", 0, "expr"), expression)
        analysis = []
        findings = hygiene.check(model, query_analysis=analysis)
        return findings, analysis[0]

    def test_text_heuristic_ignores_quoted_strings_and_comments(self):
        for expression in (
            'up{note="requests_total"}',
            'up # rate(fake_total[5m]) + other_total',
        ):
            with self.subTest(expression=expression):
                findings, analysis = self._inspect(expression)
                self.assertEqual([], findings)
                self.assertEqual("text_heuristic", analysis["mode"])
                self.assertEqual([], analysis["gaps"])

    def test_text_heuristic_checks_rate_and_counter_calls(self):
        findings, analysis = self._inspect('rate(a_total[5m]) + b_total')
        self.assertEqual(["target-rate-interval", "target-counter-agg"],
                         [finding.rule for finding in findings])
        self.assertIn("'b_total'", findings[-1].detail)
        self.assertEqual("text_heuristic", analysis["mode"])
        self.assertEqual([], analysis["gaps"])

    def test_unresolved_templates_are_reported_without_guessing_values(self):
        for expression, rules in (
            ('increase(requests_total[$__range])', []),
            ('increase(requests_total[${__range}])', []),
            ('rate(a_total[${__rate_interval}]) + rate(b_total[5m])', ["target-rate-interval"]),
            ('rate(a_total[$__rate_interval]) + rate(b_total[5m])', ["target-rate-interval"]),
            ('rate(a_total[${window:raw}])', ["target-rate-interval"]),
            ('up{host="[[host]]"}', []),
        ):
            with self.subTest(expression=expression):
                findings, analysis = self._inspect(expression)
                self.assertEqual(rules, [finding.rule for finding in findings])
                self.assertEqual("text_heuristic", analysis["mode"])
                self.assertEqual(["promql_template_unresolved"], analysis["gaps"])

    def test_over_limit_queries_are_explicitly_skipped(self):
        findings, analysis = self._inspect('up' + ' ' * hygiene.MAX_TEXT + ' + requests_total')
        self.assertEqual([], findings)
        self.assertEqual("not_checked", analysis["mode"])
        self.assertEqual(["expression_truncated"], analysis["gaps"])


class JsonReportTest(unittest.TestCase):
    """The CLI produces one complete report, including refusals, for machine consumers."""

    def _report(self, content: str | None, exit_code: int, *options: str) -> dict:
        code, stdout, stderr = invoke_cli(content, "--format", "json", *options)
        self.assertEqual(exit_code, code, stderr)
        self.assertEqual("", stderr)
        report = json.loads(stdout)
        self.assertEqual("static_hygiene_only", report["coverage"])
        return report

    def test_clean_report_counts_nested_panels_without_claiming_query_validation(self) -> None:
        model = clean_model()
        model["panels"] = [{"type": "row", "panels": model["panels"]}]
        report = self._report(json.dumps({"meta": {}, "dashboard": model}), 0)
        self.assertEqual({
            "ok": True, "coverage": "static_hygiene_only", "title": "Checkout / Health",
            "panel_count": 1, "findings": [], "errors": [],
            "query_analysis": [{"location": "Is checkout error ratio breaching target? [A]",
                                "mode": "text_heuristic", "gaps": ["promql_template_unresolved"]}],
        }, report)

    def test_advisory_only_dashboard_exits_zero_with_severity(self) -> None:
        model = clean_model()
        panel = model["panels"][0]
        panel.update(title="", description="", datasource={"type": "prometheus", "uid": "fixed"})
        panel["fieldConfig"] = {"defaults": {}, "overrides": [
            {"matcher": {"id": "byName", "options": "value"},
             "properties": [{"id": "unit", "value": "s"}]}]}
        model.update(tags=[])
        model["templating"]["list"][1]["allValue"] = ""
        report = self._report(json.dumps(model), 0)
        self.assertEqual({"panel-title", "panel-description", "panel-units", "panel-no-value",
                          "panel-datasource", "dashboard-tags", "template-all-value"},
                         {finding["rule"] for finding in report["findings"]})
        self.assertEqual({"advisory"}, {finding["severity"] for finding in report["findings"]})
        units = next(f for f in report["findings"] if f["rule"] == "panel-units")
        self.assertIn("overrides", units["detail"])
        all_value = next(f for f in report["findings"] if f["rule"] == "template-all-value")
        self.assertNotIn("set one", all_value["detail"])

    def test_query_and_missing_target_require_review_not_a_defect_verdict(self) -> None:
        for targets, rule in (([], "panel-no-targets"),
                              ([{"refId": "A", "expr": "requests_total"}], "target-counter-agg"),
                              ([{"refId": "A", "expr": "rate(requests_total[5m])"}],
                               "target-rate-interval")):
            with self.subTest(rule=rule):
                model = clean_model_with(("panels", 0, "targets"), targets)
                report = self._report(json.dumps(model), 1)
                finding = next(f for f in report["findings"] if f["rule"] == rule)
                self.assertEqual("review", finding["severity"])
                self.assertTrue(report["ok"])

    def test_stdlib_only_cli_reports_clean_text_heuristic_without_gaps(self) -> None:
        model = clean_model_with(("panels", 0, "targets", 0, "expr"), "up")
        result = isolated_cli(json.dumps(model), "--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("", result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual("static_hygiene_only", report["coverage"])
        self.assertEqual([], report["findings"])
        self.assertEqual([{"location": "Is checkout error ratio breaching target? [A]",
                           "mode": "text_heuristic", "gaps": []}],
                         report["query_analysis"])

    def test_advisories_are_structured_and_quiet_keeps_the_complete_report(self) -> None:
        model = clean_model()
        model["panels"][0].pop("description")
        report = self._report(json.dumps(model), 0)
        self.assertTrue(report["ok"])
        self.assertEqual([], report["errors"])
        self.assertEqual([{
            "rule": "panel-description", "where": model["panels"][0]["title"],
            "detail": "no description; add a tooltip if interpretation needs context",
            "severity": "advisory",
        }], report["findings"])
        self.assertEqual(report, self._report(json.dumps(model), 0, "--quiet"))

    def test_duplicate_ids_include_rows_and_keep_other_findings(self) -> None:
        model = clean_model()
        panel = model["panels"][0]
        model["panels"].append({"type": "row", "id": 2, "panels": [{**panel, "title": "Other", "targets": []}]})
        report = self._report(json.dumps(model), 1)
        self.assertEqual(2, report["panel_count"])
        findings = {finding["rule"]: finding for finding in report["findings"]}
        self.assertEqual({"duplicate-panel-id", "panel-no-targets"}, set(findings))
        duplicate = findings["duplicate-panel-id"]
        self.assertEqual("review", duplicate["severity"])
        self.assertIn("$.panels[0]", duplicate["detail"])
        self.assertIn("$.panels[1].panels[0]", duplicate["detail"])

        model["panels"][1]["panels"] = []
        model["panels"][1]["id"] = panel["id"]
        report = self._report(json.dumps(model), 1)
        self.assertEqual(1, report["panel_count"])
        self.assertEqual(["duplicate-panel-id"], [f["rule"] for f in report["findings"]])

    def test_unresolved_library_panel_is_a_coverage_gap(self) -> None:
        ref = {"uid": "shared", "name": "Shared"}
        v2 = v2_model()
        v2["elements"]["panel-1"] = {"kind": "LibraryPanel", "spec": {"id": 1, "libraryPanel": ref}}
        classic = clean_model()
        classic["panels"] = [{"id": 1, "libraryPanel": ref}]
        for model in (classic, v2):
            with self.subTest(v2="elements" in model):
                report = self._report(json.dumps(model), 0)
                self.assertEqual(["panel-library-unresolved"], [f["rule"] for f in report["findings"]])
                self.assertEqual("advisory", report["findings"][0]["severity"])

    def test_untyped_override_cannot_inherit_the_panel_query_language(self) -> None:
        model = clean_model()
        model["panels"][0]["targets"][0].update(datasource={"uid": "[[remote]]"}, expr="errors_total")
        report = self._report(json.dumps(model), 0)
        self.assertEqual(["target-datasource-unknown"], [f["rule"] for f in report["findings"]])
        self.assertEqual("not_checked", report["query_analysis"][0]["mode"])
        self.assertEqual(["datasource_type_unknown"], report["query_analysis"][0]["gaps"])

    def test_v2_duplicate_ids_identify_both_elements(self) -> None:
        model = v2_model()
        model["elements"]["other"] = copy.deepcopy(model["elements"]["panel-1"])
        items = model["layout"]["spec"]["rows"][0]["spec"]["layout"]["spec"]["items"]
        items.append(copy.deepcopy(items[0]))
        items[1]["spec"]["element"]["name"] = "other"
        report = self._report(json.dumps(model), 1)
        self.assertTrue(report["ok"])
        self.assertEqual(["duplicate-panel-id"], [f["rule"] for f in report["findings"]])
        self.assertIn("panel-1", report["findings"][0]["detail"])
        self.assertIn("other", report["findings"][0]["detail"])

    def test_v2_models_are_mapped_and_every_rule_still_applies(self) -> None:
        for wrapped in (False, True):
            with self.subTest(wrapped=wrapped):
                report = self._report(json.dumps(v2_model(wrapped=wrapped)), 0)
                self.assertTrue(report["ok"])
                self.assertEqual(([], 1), (report["findings"], report["panel_count"]))
                classic = self._report(json.dumps(clean_model()), 0)
                self.assertEqual([item["mode"] for item in classic["query_analysis"]],
                                 [item["mode"] for item in report["query_analysis"]])
        model = v2_model()
        panel = model["elements"]["panel-1"]["spec"]
        panel["vizConfig"]["spec"]["fieldConfig"]["defaults"].pop("unit")
        panel["data"]["spec"]["queries"][0]["spec"]["query"]["spec"]["expr"] = "sum(rate(x_total[5m]))"
        model["variables"][1]["spec"].pop("allValue")
        report = self._report(json.dumps(model), 1)
        self.assertEqual({"panel-units", "target-rate-interval", "template-all-value"},
                         {finding["rule"] for finding in report["findings"]})

    def test_full_reader_output_checks_the_native_v2_dashboard(self) -> None:
        resource = v2_model(wrapped=True)
        legacy = {"meta": {"apiVersion": resource["apiVersion"]}, "dashboard": clean_model()}
        grafana = Mock(organization=1)
        grafana.read.side_effect = [legacy, resource]
        result = hygiene.reader._dashboard(grafana, SimpleNamespace(uid="checkout-health", panel=None))
        self.assertEqual(self._report(json.dumps(resource), 0), self._report(json.dumps(result), 0))

        # The saved resource can change independently of the reader's derived panel view.
        result["dashboard"]["spec"]["elements"]["panel-1"]["spec"]["data"]["spec"]["queries"] = []
        report = self._report(json.dumps(result), 1)
        self.assertEqual(["panel-no-targets"], [finding["rule"] for finding in report["findings"]])

    def test_malformed_v2_fields_return_a_single_structured_error(self) -> None:
        for field in ("layout", "variable", "transformation"):
            with self.subTest(field=field):
                spec = v2_model()
                if field == "layout":
                    spec["layout"]["kind"] = []
                elif field == "variable":
                    spec["variables"][0]["kind"] = {}
                else:
                    data = spec["elements"]["panel-1"]["spec"]["data"]["spec"]
                    data["transformations"] = [{"group": "reduce", "spec": ["bad"]}]
                report = self._report(json.dumps(spec), 2)
                self.assertEqual(["unsupported_v2"], [error["code"] for error in report["errors"]])
                self.assertIn("invalid_panel_tree", report["errors"][0]["detail"])
                self.assertIsNone(report["panel_count"])

    def test_invalid_and_unsupported_inputs_return_json_errors(self) -> None:
        for content, code, detail in (
            (None, "input_read_error", "cannot check"),
            ("{", "invalid_json", "cannot check"),
            (json.dumps({"panels": [None]}), "invalid_shape", "$.panels[0]"),
            (json.dumps({"meta": {}, "dashboard": {"apiVersion": "dashboard.grafana.app/v2", "spec": []}}),
             "invalid_shape", "$.dashboard.spec"),
            (json.dumps({"ok": True, "operation": "dashboard", "dashboard": {"uid": "demo"},
                         "panel_id": 1, "panel": clean_model()["panels"][0]}), "unsupported_model", "no `panels` key"),
            (json.dumps({"title": "v2", "elements": {}, "layout": {}}),
             "unsupported_v2", "dashboard-linter"),
            (json.dumps({"title": "v2", "elements": {}, "layout": {"kind": "CanvasLayout", "spec": {"items": []}}}),
             "unsupported_v2", "unsupported_dashboard_model"),
            (json.dumps({"title": "missing panels"}), "unsupported_model", "no `panels` key"),
            # Valid row nesting reaches either the decoder or row-walk recursion limit.
            # Nested arrays instead become invalid_shape when a decoder accepts their depth.
            ('{"panels":[' + '{"type":"row","panels":[' * 1_500
             + '{"type":"timeseries","title":"t"}' + "]}" * 1_500 + "]}",
             "input_too_deep", "cannot check"),
        ):
            with self.subTest(code=code):
                report = self._report(content, 2)
                self.assertFalse(report["ok"])
                self.assertIsNone(report["panel_count"])
                self.assertEqual([], report["findings"])
                self.assertEqual(1, len(report["errors"]))
                self.assertEqual(code, report["errors"][0]["code"])
                self.assertIn(detail, report["errors"][0]["detail"])

    def test_unicode_and_control_characters_round_trip_as_escaped_json(self) -> None:
        model = clean_model()
        model["title"] = 'Health \u2192 "checkout"\n\U0001f680'
        model["panels"][0]["title"] = 'Panel \u2192 "errors"\n\U0001f680'
        model["panels"][0].pop("description")
        code, stdout, stderr = invoke_cli(json.dumps(model), "--format", "json")
        self.assertEqual(0, code, stderr)
        self.assertEqual("", stderr)
        self.assertTrue(stdout.isascii())
        report = json.loads(stdout)
        self.assertEqual(model["title"], report["title"])
        self.assertEqual(model["panels"][0]["title"], report["findings"][0]["where"])

    def test_legacy_text_default_and_explicit_text_keep_findings_and_summary(self) -> None:
        model = clean_model()
        model["panels"][0].pop("description")
        expected = (
            "panel-description [advisory]: Is checkout error ratio breaching target?\n"
            "    no description; add a tooltip if interpretation needs context\n\n"
            "'Checkout / Health': 0 review-required, 1 advisory finding(s) across 1 panel(s)\n"
        )
        for options in ((), ("--format", "text")):
            with self.subTest(options=options):
                self.assertEqual((0, expected, ""), invoke_cli(json.dumps(model), *options))
        self.assertEqual((0, expected.splitlines()[-1] + "\n", ""),
                         invoke_cli(json.dumps(model), "--format", "text", "--quiet"))


class ExitCodeTest(unittest.TestCase):
    """CI contract: 0 no review findings, 1 review required, 2 uncheckable."""

    def _run(self, model) -> int:
        code, _, stderr = invoke_cli(json.dumps(model), "--quiet")
        self.assertNotIn("Traceback", stderr)
        return code

    def test_clean_exits_zero(self) -> None:
        self.assertEqual(0, self._run(clean_model()))

    def test_review_required_exits_one(self) -> None:
        model = clean_model()
        model["panels"][0]["targets"] = []
        result = isolated_cli(json.dumps(model), "--quiet")
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertEqual("", result.stderr)
        self.assertIn("1 review-required", result.stdout)

    def test_v2_dashboard_is_refused_not_silently_passed(self) -> None:
        # The dangerous failure: reporting "0 violations" for a model whose panels were never read.
        self.assertEqual(2, self._run({"title": "v2", "elements": {}, "layout": {}}))

    def test_a_model_without_panels_is_refused(self) -> None:
        self.assertEqual(2, self._run({"title": "nope"}))

    def test_unreadable_file_exits_two(self) -> None:
        code, stdout, stderr = invoke_cli(None, "--quiet")
        self.assertEqual(2, code)
        self.assertEqual("", stdout)
        self.assertIn("cannot check", stderr)
        self.assertNotIn("Traceback", stderr)

    def test_input_too_deep_to_decode_exits_two_not_one(self) -> None:
        # The JSON decoder overflows the stack; a crash would exit 1, which reads as "violations".
        result = isolated_cli('{"panels":' + "[" * 100_000 + "]" * 100_000 + "}", "--quiet")
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertIn("cannot check", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_rows_nested_too_deep_to_walk_exit_two_not_one(self) -> None:
        # A decoder that accepts deep JSON leaves the row walk to overflow instead; same contract.
        rows = 1_500
        result = isolated_cli('{"tags":["t"],"panels":[' + '{"type":"row","panels":[' * rows
                              + '{"type":"timeseries","title":"t"}' + "]}" * rows + "]}", "--quiet")
        self.assertEqual(2, result.returncode, result.stderr)
        self.assertIn("cannot check", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("maximum recursion depth exceeded", result.stderr)

    def test_null_dashboard_title_renders_as_untitled(self) -> None:
        model = clean_model()
        model["title"] = None
        stdout, stderr = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.json"
            path.write_text(json.dumps(model), encoding="utf-8")
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = hygiene.main([str(path), "--quiet"])
        self.assertEqual(0, code, stderr.getvalue())
        self.assertIn("'<untitled>'", stdout.getvalue())

    def test_reader_module_loads_lazily_on_first_use(self) -> None:
        fresh = load_path(MODULE, "_dashboard_hygiene_lazy_probe")
        self.assertIsNone(fresh._reader_cache)
        loaded = fresh._load_reader()
        self.assertIs(loaded, fresh._reader_cache)
        self.assertIn("_dashboard_hygiene_grafana_read", sys.modules)

    def test_a_title_the_output_encoding_cannot_represent_still_reports(self) -> None:
        # Captured output may default to a legacy code page; `-I` would ignore PYTHONIOENCODING.
        model = clean_model()
        model["title"] = "Checkout → Health"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.json"
            path.write_text(json.dumps(model), encoding="utf-8")
            result = subprocess.run([sys.executable, "-S", str(MODULE), str(path)], capture_output=True,
                                    env={**os.environ, "PYTHONIOENCODING": "ascii"}, check=False)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("Checkout → Health".encode(), result.stdout)

    def test_malformed_shape_exits_two_and_reports_one_stderr_line(self) -> None:
        content = json.dumps({"meta": {}, "dashboard": {"panels": [None]}})
        result = isolated_cli(content, "--quiet")
        self.assertEqual(2, result.returncode)
        self.assertEqual("", result.stdout)
        self.assertEqual(1, len(result.stderr.splitlines()))
        self.assertIn("cannot check", result.stderr)
        self.assertTrue(result.stderr.rstrip().endswith(": $.dashboard.panels[0] must be an object"), result.stderr)

    def test_optional_null_fields_distinguish_advisories_from_review(self) -> None:
        for path, expected in (
            (("panels",), 0),
            (("panels", 0, "type"), 0),
            (("panels", 0, "title"), 0),
            (("panels", 0, "description"), 0),
            (("panels", 0, "fieldConfig"), 0),
            (("panels", 0, "fieldConfig", "defaults"), 0),
            (("panels", 0, "targets"), 1),
            (("templating",), 0),
            (("templating", "list"), 0),
            (("templating", "list", 1, "allValue"), 0),
        ):
            with self.subTest(path=path):
                self.assertEqual(expected, self._run(clean_model_with(path, None)))

    def test_valid_wrappers_rows_and_opaque_plugin_queries_still_pass(self) -> None:
        nested = clean_model()
        nested["panels"] = [{"type": "row", "panels": nested["panels"]}]
        plugin = clean_model()
        plugin["panels"][0]["datasource"] = {"type": "custom-plugin", "uid": "${datasource}"}
        plugin["panels"][0]["targets"][0] = {"refId": "A", "query": {"pluginSpecific": [1, 2]}}
        legacy = clean_model()
        legacy["panels"][0]["datasource"] = "legacy datasource name"
        for model in ({"apiVersion": "dashboard.grafana.app/v1", "spec": clean_model()},
                      {"meta": {}, "dashboard": clean_model()}, nested, plugin, legacy):
            with self.subTest(model=model):
                self.assertEqual(0, self._run(model))


if __name__ == "__main__":
    unittest.main(verbosity=2)
