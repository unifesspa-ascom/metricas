import copy
import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import stories_alert as alert  # noqa: E402

spec = importlib.util.spec_from_file_location("stories_collector", ROOT / "scripts/update_stories.py")
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


def item(value, version="v26.0", at="2026-12-01T10:00:00+00:00"):
    return {"status": "confirmed", "value": value, "api_metric": "views", "api_version": version,
            "response_structure": "values", "period": "lifetime", "checked_at": at}


def run(rid, status, version="v26.0", issues=()):
    return {"id": rid, "api_version": version, "status": status, "listing_status": "complete",
            "insights_status": "complete" if status == "complete" else "partial", "issues": list(issues)}


def ledger():
    return {"source": {"provider": "meta_graph_api", "api_version": "v21.0"},
            "stories": {"1": {"snapshots": [{"run_id": "a", "metrics": {"views": item(100, "v21.0"), "reach": dict(item(60, "v21.0"), api_metric="reach")}}]}},
            "runs": [run("a", "complete", "v21.0")]}


class StoriesAlert(unittest.TestCase):
    def test_complete_run_has_no_alert_lines(self):
        r = alert.report(ledger())
        self.assertEqual((r["level"], r["lines"]), ("notice", []))

    def test_partial_run_warns_and_never_replaces_confirmed_values(self):
        data = ledger()
        unavailable = {"status": "unavailable", "category": "network_stopped", "checked_at": "2026-12-02T10:00:00+00:00"}
        data["stories"]["1"]["snapshots"].append({"run_id": "b", "metrics": {"views": unavailable, "reach": unavailable}})
        data["runs"].append(run("b", "partial", issues=[{"stage": "insights", "metric": "views", "category": "network_stopped", "count": 2}]))
        before = collector.latest_confirmed(data["stories"]["1"], "views")
        r = alert.report(data)
        self.assertEqual(r["level"], "warning")
        self.assertIn("insights/views/network_stopped ×2", r["summary"])
        self.assertIn("1/1", r["summary"])
        self.assertEqual(before["value"], 100)
        self.assertEqual(collector.latest_confirmed(data["stories"]["1"], "views")["value"], 100)

    def test_recurring_partial_runs_escalate_to_error(self):
        data = ledger()
        for n in range(alert.STREAK_ERROR):
            data["runs"].append(run(f"p{n}", "partial"))
        self.assertEqual(alert.report(data)["level"], "error")
        self.assertEqual(alert.non_complete_streak(data["runs"]), alert.STREAK_ERROR)

    def test_effective_version_is_reported_without_touching_the_header(self):
        data = ledger()
        snapshot = copy.deepcopy(data)
        data["runs"].append(run("c", "complete"))
        data["stories"]["1"]["snapshots"].append({"run_id": "c", "metrics": {"views": item(120)}})
        r = alert.report(data)
        self.assertEqual(r["versions"], ["v21.0", "v26.0"])
        self.assertIn("Versão da Graph API na última execução: **v26.0**", r["summary"])
        self.assertEqual(data["source"], snapshot["source"])

    def test_real_ledger_is_reported_read_only(self):
        path = ROOT / "dados/stories.json"
        before = path.read_bytes()
        import json
        r = alert.report(json.loads(before))
        self.assertIn(r["level"], ("notice", "warning", "error"))
        self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
