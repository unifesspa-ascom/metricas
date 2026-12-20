"""Schema of dados/contas.json: optional completeness fields and rollback compatibility (offline)."""
import copy,datetime as dt,json,pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import account_observations as a
import account_schema as s

CAPTURED="2026-12-21T10:47:00-03:00"
def legacy(day="2026-12-19"):
    d=dt.date.fromisoformat(day)
    return {"api_version":"v26.0","captured_at":day+"T14:56:51-03:00","date":day,"networks":{"facebook":{"followers_count":1,"insights":{}},"instagram":{"followers_count":2,"insights":{}}},
            "requested_since":str(d-dt.timedelta(days=1)),"requested_until":day}
def ok(): return {"status":"ok"}
def bad(status,reason="r",**kw): return {"status":status,"reason":reason,**kw}
def new_obs():
    """New-format observation: Facebook partial (one permission error, one stale bucket), Instagram with every call refused."""
    fb_cov={"followers_count":ok(),**{m:ok() for m in s.FB_METRICS}}
    fb_ins={m:{"value":0 if m=="page_media_view" else 4,"end_time":"2026-12-21T08:00:00+00:00"} for m in s.FB_METRICS}
    del fb_ins["page_views_total"]; fb_cov["page_views_total"]=bad(s.PERMISSION,"meta_10")
    del fb_ins["page_post_engagements"]
    fb_cov["page_post_engagements"]=bad(s.NO_DATA,"requested_period_missing",last_valid={"value":3,"end_time":"2026-12-20T08:00:00+00:00","lag_days":1})
    ig_cov={"followers_count":bad(s.PERMISSION,"meta_10"),**{m:bad(s.PERMISSION,"meta_10") for m in s.IG_METRICS},s.FLOW_KEY:bad(s.PERMISSION,"meta_10"),
            s.NETWORK_KEY:bad(s.PERMISSION,"all_items")}
    nets={"facebook":{"followers_count":9,"insights":fb_ins,"coverage":fb_cov},"instagram":{"insights":{},"coverage":ig_cov}}
    return {"api_version":"v26.0","captured_at":CAPTURED,"date":"2026-12-21","requested_since":"2026-12-20","requested_until":"2026-12-21",
            "networks":nets,"collection":s.summarize_all(nets),
            "reference":{"facebook":"native_end_time","instagram":s.INSTAGRAM_BASIS,"instagram_window":{"since":"2026-12-20T00:00:00-03:00","until":"2026-12-20T23:59:59-03:00"}}}
def doc(*o): return {"schema_version":1,"source":"Meta Graph API","observations":list(o)}

class Compatible(unittest.TestCase):
    def test_real_history_and_mixed_history_validate(self):
        path=pathlib.Path(__file__).resolve().parents[1]/"dados"/"contas.json"
        s.validate(json.loads(path.read_text(encoding="utf-8")))
        s.validate(doc(legacy("2026-12-19"),legacy("2026-12-20"),new_obs()))
        s.validate(doc(new_obs()))
    def test_new_fields_are_optional_and_history_is_never_rewritten(self):
        before=doc(legacy("2026-12-19"),legacy("2026-12-20")); frozen=copy.deepcopy(before)
        after=a.merge(before,new_obs())
        self.assertEqual(after["observations"][:2],frozen["observations"]); self.assertEqual(before,frozen)
    def test_rollback_recovery_legacy_collector_keeps_working_on_extended_history(self):
        # After a rollback the collector emits observations WITHOUT the optional fields.
        # The extended history must stay valid and accept the legacy-format observation.
        extended=doc(legacy("2026-12-19"),new_obs())
        s.validate(extended)
        nxt=legacy("2026-12-22")
        after=a.merge(extended,nxt)
        self.assertEqual(len(after["observations"]),3)
        self.assertEqual(after["observations"][:2],extended["observations"])
        self.assertNotIn("collection",after["observations"][2])
        s.validate(after)
        self.assertEqual(a.merge(after,legacy("2026-12-22")),after)    # same day: unchanged
    def test_followers_only_summary(self):
        self.assertEqual(s.summarize("facebook",legacy()["networks"]["facebook"]),{"status":"no_data_available","expected":7,"observed":1})

class Strict(unittest.TestCase):
    def mutate(self,fn):
        d=doc(new_obs()); fn(d["observations"][0]); return d
    def rejects(self,fn):
        with self.assertRaises(Exception): s.validate(self.mutate(fn))
    def test_coverage_consistency(self):
        self.rejects(lambda o:o["networks"]["facebook"]["coverage"].update(page_media_view=bad(s.NO_DATA)))          # value stored but marked missing
        self.rejects(lambda o:o["networks"]["facebook"]["insights"].pop("page_media_view"))                           # ok without a value
        self.rejects(lambda o:o["networks"]["facebook"]["coverage"].pop("page_media_view"))                           # silent absence
        self.rejects(lambda o:o["networks"]["facebook"]["coverage"].update(page_views_total=bad(s.PERMISSION,"https://x")))
        self.rejects(lambda o:o["networks"]["facebook"]["coverage"].update(page_views_total={"status":"made_up","reason":"x"}))
        self.rejects(lambda o:o["networks"]["facebook"]["coverage"].update(page_views_total={"status":"ok","reason":"x"}))
    def test_network_diagnosis_only_without_values(self):
        self.rejects(lambda o:o["networks"]["facebook"]["coverage"].update(network=bad(s.PERMISSION)))
        self.rejects(lambda o:o["networks"]["instagram"]["coverage"].pop("network"))
    def test_summary_and_reference_are_derived_or_exact(self):
        self.rejects(lambda o:o["collection"].update(status="complete"))
        self.rejects(lambda o:o["reference"].update(instagram="confirmed"))
        self.rejects(lambda o:o["reference"]["instagram_window"].update(since="2026-12-19T00:00:00-03:00"))
    def test_last_valid_is_a_lagged_valid_counter_never_a_current_value(self):
        for bad_lv in ({"value":3,"end_time":"2026-12-21T08:00:00+00:00","lag_days":0},{"value":-1,"end_time":"2026-12-20T08:00:00+00:00","lag_days":1},
                       {"value":True,"end_time":"2026-12-20T08:00:00+00:00","lag_days":1},{"value":3,"end_time":"2026-12-20T08:00:00+00:00","lag_days":2},{"value":3}):
            self.rejects(lambda o,b=bad_lv:o["networks"]["facebook"]["coverage"]["page_post_engagements"].update(last_valid=b))
    def test_stale_bucket_cannot_be_stored_as_current(self):
        self.rejects(lambda o:o["networks"]["facebook"]["insights"].update(page_media_view={"value":1,"end_time":"2026-12-20T08:00:00+00:00"}))
    def test_observation_without_any_value_is_not_valid(self):
        def wipe(o):
            for r in o["networks"].values():
                r.pop("followers_count",None); r["insights"].clear()
            o["networks"]["facebook"]["coverage"]={"followers_count":bad(s.COMMUNICATION),**{m:bad(s.COMMUNICATION) for m in s.FB_METRICS},"network":bad(s.COMMUNICATION,"all_items")}
            o["collection"]=s.summarize_all(o["networks"])
        self.rejects(wipe)

class SameDay(unittest.TestCase):
    NOW=dt.datetime(2026,12,21,10,47,tzinfo=s.BRT)
    def test_skip_when_today_already_has_an_observation(self):
        self.assertTrue(a.already_observed(doc(legacy("2026-12-21")),self.NOW))
        self.assertFalse(a.already_observed(doc(legacy("2026-12-20")),self.NOW))
        self.assertFalse(a.already_observed(doc(),self.NOW))
    def test_publish_without_candidate_is_a_noop(self):
        import tempfile
        with tempfile.TemporaryDirectory() as w:
            a.publish(pathlib.Path("."),pathlib.Path(w))   # no candidate.json: nothing to publish, no error
if __name__=="__main__": unittest.main()
