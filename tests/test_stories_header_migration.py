"""Migração do cabeçalho source.api_version de dados/stories.json (D5). Totalmente offline."""
import copy, importlib.util, json, pathlib, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import migrate_stories_header as mig  # noqa: E402

spec = importlib.util.spec_from_file_location("update_stories_m", ROOT / "scripts/update_stories.py")
col = importlib.util.module_from_spec(spec)
spec.loader.exec_module(col)
from zoneinfo import ZoneInfo  # noqa: E402

ZONE = ZoneInfo(col.LOCAL_ZONE)


class HeaderMigration(unittest.TestCase):
    def legacy(self):
        d = json.loads((ROOT / "dados/stories.json").read_text(encoding="utf-8"))
        del d["source"]["api_version_initial"]
        return d

    def test_migration_only_adds_initial_version_and_touches_no_history(self):
        d = self.legacy()
        out = mig.migrate(d)
        self.assertEqual(out["source"]["api_version_initial"], d["source"]["api_version"])
        self.assertEqual(out["source"]["api_version"], d["source"]["api_version"])
        self.assertEqual(out["runs"], d["runs"])
        self.assertEqual(out["stories"], d["stories"])
        self.assertEqual({k: v for k, v in out["source"].items() if k != "api_version_initial"}, d["source"])

    def test_no_historical_record_gets_a_new_version(self):
        d = self.legacy()
        before = [r["api_version"] for r in d["runs"]]
        out = mig.migrate(d)
        self.assertEqual([r["api_version"] for r in out["runs"]], before)
        self.assertTrue({"v21.0", "v26.0"} <= set(before) or set(before) <= {"v21.0", "v26.0"})

    def test_migration_is_not_repeatable(self):
        with self.assertRaises(SystemExit):
            mig.migrate(mig.migrate(self.legacy()))

    def test_validator_accepts_legacy_and_migrated_headers(self):
        legacy = self.legacy()
        col.validate_document(legacy, ZONE)
        col.validate_document(mig.migrate(legacy), ZONE)

    def test_validator_rejects_initial_version_that_contradicts_header(self):
        bad = mig.migrate(self.legacy())
        bad["source"]["api_version_initial"] = "v26.0"
        with self.assertRaises(col.Problem):
            col.validate_document(bad, ZONE)

    def test_committed_file_is_migrated_and_valid(self):
        d = json.loads((ROOT / "dados/stories.json").read_text(encoding="utf-8"))
        self.assertEqual(d["source"]["api_version_initial"], "v21.0")
        col.validate_document(d, ZONE)

    def test_new_documents_carry_both_fields(self):
        e = col.empty_document()
        self.assertEqual(e["source"]["api_version_initial"], e["source"]["api_version"])

    def test_script_rewrites_file_with_one_added_line(self):
        raw = (ROOT / "dados/stories.json").read_text(encoding="utf-8")
        legacy = json.dumps(self.legacy(), ensure_ascii=False, indent=2) + "\n"
        with tempfile.TemporaryDirectory() as t:
            p = pathlib.Path(t) / "stories.json"
            p.write_text(legacy, encoding="utf-8")
            mig.main(p)
            self.assertEqual(p.read_text(encoding="utf-8"), raw)


if __name__ == "__main__":
    unittest.main()
