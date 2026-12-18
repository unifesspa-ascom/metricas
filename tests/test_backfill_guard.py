import copy
import datetime as dt
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import backfill_guard as guard  # noqa: E402

TODAY = dt.date(2026, 12, 18)


def plan(**kw):
    base = {"mode": "series", "start_year": "2026", "end_year": "2026", "start_date": "", "end_date": "",
            "only_pub_stories": "true", "skip_instagram": "false", "skip_engagement": "false", "dry_run": "false"}
    base.update(kw)
    return guard.build_plan(base, TODAY)


class InputValidation(unittest.TestCase):
    def test_default_year_run(self):
        p = plan()
        self.assertEqual(p["runs"], [["--year", "2026"]])
        self.assertEqual(p["windows"], [["2026-01-01", "2026-12-31"]])

    def test_date_range_and_flags(self):
        p = plan(start_date="2026-10-01", end_date="2026-12-01", skip_instagram="true", dry_run="true")
        self.assertEqual(p["runs"], [["--start", "2026-10-01", "--end", "2026-12-01", "--skip-instagram", "--dry-run"]])
        self.assertTrue(p["dry_run"])

    def test_year_span_creates_one_run_per_year(self):
        self.assertEqual([r[1] for r in plan(start_year="2024", end_year="2026")["runs"]], ["2024", "2025", "2026"])

    def test_shell_metacharacters_and_bad_values_are_rejected(self):
        for kw in ({"start_year": "2026; rm -rf /"}, {"end_year": "$(id)"}, {"start_date": "2026-01-01 && x", "end_date": "2026-02-01"},
                   {"start_date": "2026-02-01", "end_date": "2026-01-01"}, {"start_date": "2026-01-01"},
                   {"end_date": "2027-01-01", "start_date": "2026-12-01"}, {"mode": "x"}, {"dry_run": "yes"},
                   {"start_year": "2020", "end_year": "2026"}, {"start_year": "2027", "end_year": "2027"},
                   {"start_date": "2020-01-01", "end_date": "2026-12-01"}):
            with self.assertRaises(guard.GuardError, msg=str(kw)):
                plan(**kw)

    def test_unsupported_content_mode_fails_explicitly(self):
        with self.assertRaises(guard.GuardError):
            plan(mode="conteudo")

    def test_unsupported_option_is_reported_not_silently_hidden(self):
        self.assertTrue(plan(skip_engagement="true")["warnings"])


OLD = {"atualizado": "2026-12-01", "series": {"facebook": {"visualizacoes": {"2026-11-01": 10, "2026-12-01": 5}}, "instagram": {}},
       "conteudo": {"2025": {"facebook": [{"feed": 3}, None, None, None]}, "2026": {"facebook": [{"feed": 1}, None, None, {"feed": 2}]}}}


class Preservation(unittest.TestCase):
    def test_additions_and_updates_inside_window_pass(self):
        new = copy.deepcopy(OLD)
        new["series"]["facebook"]["visualizacoes"]["2026-12-01"] = 6
        new["series"]["facebook"]["visualizacoes"]["2026-12-02"] = 7
        problems, updated = guard.compare(OLD, new, [["2026-12-01", "2026-12-31"]])
        self.assertEqual((problems, updated), ([], 1))

    def test_removed_day_series_or_quarter_fails(self):
        new = copy.deepcopy(OLD)
        del new["series"]["facebook"]["visualizacoes"]["2026-11-01"]
        self.assertTrue(guard.compare(OLD, new, [["2026-01-01", "2026-12-31"]])[0])
        new = copy.deepcopy(OLD)
        del new["series"]["facebook"]["visualizacoes"]
        self.assertTrue(guard.compare(OLD, new, [["2026-01-01", "2026-12-31"]])[0])
        new = copy.deepcopy(OLD)
        new["conteudo"]["2026"]["facebook"][3] = None
        self.assertTrue(guard.compare(OLD, new, [["2026-01-01", "2026-12-31"]])[0])

    def test_change_outside_window_or_in_consolidated_quarter_fails(self):
        new = copy.deepcopy(OLD)
        new["series"]["facebook"]["visualizacoes"]["2026-11-01"] = 99
        self.assertTrue(guard.compare(OLD, new, [["2026-12-01", "2026-12-31"]])[0])
        new = copy.deepcopy(OLD)
        new["conteudo"]["2025"]["facebook"][0]["feed"] = 9
        self.assertTrue(guard.compare(OLD, new, [["2025-01-01", "2025-12-31"]])[0])

    def test_open_quarter_may_be_recalculated(self):
        new = copy.deepcopy(OLD)
        new["conteudo"]["2026"]["facebook"][3]["feed"] = 4
        self.assertEqual(guard.compare(OLD, new, [["2026-10-01", "2026-12-31"]])[0], [])

    def test_invalid_structure_is_an_error(self):
        with self.assertRaises(guard.GuardError):
            guard.compare(OLD, {"series": []}, [])


class WorkflowHardening(unittest.TestCase):
    text = (ROOT / ".github/workflows/backfill.yml").read_text(encoding="utf-8")

    def test_no_input_is_interpolated_into_shell_commands(self):
        for block in re.findall(r"run: \|?\n?((?:\s{10,}.*\n?)+|.*)", self.text):
            self.assertNotIn("github.event.inputs", block)
        for line in self.text.splitlines():
            if line.strip().startswith("run:") or line.strip().startswith("ARGS="):
                self.assertNotIn("github.event.inputs", line)

    def test_concurrency_permissions_and_no_force_push(self):
        self.assertIn("concurrency:", self.text)
        self.assertIn("permissions: {}", self.text)
        self.assertNotIn("--force", self.text)
        self.assertNotIn("push -f", self.text)
        self.assertIn("backfill_guard.py compare", self.text)
        self.assertLess(self.text.index("backfill_guard.py compare"), self.text.index("git commit"))

    def test_functionality_and_inputs_are_preserved(self):
        for name in ("mode:", "start_year:", "end_year:", "start_date:", "end_date:", "only_pub_stories:", "skip_instagram:", "skip_engagement:"):
            self.assertIn(name, self.text)
        self.assertIn("workflow_dispatch", self.text)
        self.assertIn("FB_PAGE_ACCESS_TOKEN: ${{ secrets.FB_PAGE_ACCESS_TOKEN }}", self.text)


if __name__ == "__main__":
    unittest.main()
