import datetime as dt
import pathlib
import sys
import tempfile
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
from audit_sources import audit, posts_audit, story_audit, account_audit, markdown

START=dt.date(2026,10,1)
END=dt.date(2027,1,1)
class AuditTests(unittest.TestCase):
    def test_instagram_match_by_permalink_not_provider_id(self):
        meta={"instagram":[{"id":"1","url":"https://www.instagram.com/p/abc/","data":"2026-10-02","views":100,"alc":0}]}
        mc={"records":{"instagram-posts":[{"id":"2_3","url":"https://instagram.com/reel/abc/?x=7","date":"2026-10-02","metrics":{"views":104,"reach":25}}]}}
        r=posts_audit(meta,mc,"instagram",START,END)
        self.assertEqual(r["same_date"],1)
        self.assertEqual(r["metrics"]["views"]["within_tolerance"],1)
        self.assertEqual(r["metrics"]["reach"]["source_a_zero_source_b_positive"],1)
        self.assertEqual(r["metrics"]["shares"]["pairs"],0)
        mc["records"]["instagram-posts"][0]["date"]="2026-10-03"
        r=posts_audit(meta,mc,"instagram",START,END)
        self.assertEqual(r["different_date"],1)
        self.assertEqual(r["metrics"]["views"]["pairs"],0)

    def test_ambiguous_and_invalid_id_not_matched(self):
        meta={"instagram":[{"id":"1","url":"https://instagram.com/p/x/","data":"2026-10-02","views":3}]}
        duplicate={"id":"2","url":"https://instagram.com/p/x/","date":"2026-10-02","metrics":{"views":3}}
        mc={"records":{"instagram-posts":[duplicate,duplicate,{"id":"1","date":"2026-10-02","metrics":{"views":3}}]}}
        r=posts_audit(meta,mc,"instagram",START,END)
        self.assertEqual(r["metricool_ambiguous"],2)
        self.assertEqual(r["metricool_unmatchable"],1)
        self.assertEqual(r["shared_identity"],0)

    def test_story_zero_versus_confirmed_positive_and_capture_age(self):
        story={"id":"123","publication_date_brt":"2026-10-02","published_at":"2026-10-02T12:00:00+00:00",
               "snapshots":[{"collected_at":"2026-10-02T15:00:00+00:00","metrics":{"reach":{"status":"confirmed","value":100}}},
                            {"collected_at":"2026-10-02T18:00:00+00:00","metrics":{"reach":{"status":"unavailable","value":0}}}]}
        r=story_audit({"stories":{"123":story}},{"rows":[{"id":"123","timestamp_utc":"20261002120000","organic_reach":0,"impressions":300}]},START,END)
        self.assertEqual(r["reach"]["source_b_zero_source_a_positive"],1)
        self.assertEqual(r["graph_capture_age"],{"<6h":1})
        self.assertEqual(r["suspicious_zero_dates"],{"2026-10-02":1})
        self.assertNotIn("views",r)

    def test_daily_comparison_does_not_sum_reach_or_invent_zeros(self):
        rec={"datasets":[{"id":"sm-ig-account","records":[{"date":"2026-10-01","profile_views":12,"reach":9},{"date":"2026-10-02","profile_views":0}]}]}
        mc={"records":{"igDaily":[{"date":"2026-10-01","metrics":{"IGEV05":12,"IGEV06":None}},{"date":"2026-10-02","metrics":{"IGEV05":None}}]}}
        r=account_audit(rec,mc,START,END)
        self.assertEqual(r["instagram_views"]["exact"],1)
        self.assertEqual(r["instagram_daily_reach"]["pairs"],0)

    def test_empty_new_quarter_read_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            r=audit(root,2027,1)
            self.assertIsNone(r["posts"]["instagram"]["graph_records"])
            self.assertEqual(r["posts"]["instagram"]["metrics"]["views"]["pairs"],0)
            self.assertIn("n/d",markdown(r))
            self.assertEqual(list(root.iterdir()),[])
if __name__=="__main__":unittest.main()
