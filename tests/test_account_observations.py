import pathlib,sys,datetime as dt,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import account_observations as a
import account_schema as S

def entry(name,**kw): return {"data":[{"name":name,"period":"day",**kw}]}
def flow(labels): return entry("follows_and_unfollows",total_value={"breakdowns":[{"dimension_keys":["follow_type"],"results":[{"dimension_values":[k],"value":v} for k,v in labels.items()]}]})
class AccountTests(unittest.TestCase):
    def test_scalar_zero_and_wrong_type(self):
        for value in [None,"0",False,-1,1.5]:
            self.assertIsNone(a.total_value(entry("reach",total_value={"value":value}),"reach"))
        self.assertEqual(a.total_value(entry("reach",total_value={"value":0}),"reach"),0)
        self.assertIsNone(a.total_value(entry("views",total_value={"value":0}),"reach"))
    def test_facebook_exact_single_native_end_time(self):
        doc=entry("page_daily_follows_unique",values=[{"end_time":"2027-01-01T07:00:00+0000","value":0}])
        r=a.fb_window(doc,"page_daily_follows_unique","2026-12-31","2027-01-01")
        self.assertEqual(r,{"value":0,"end_time":"2027-01-01T07:00:00+00:00"})
        self.assertIsNone(a.fb_window(doc,"page_daily_follows_unique","2026-12-29","2026-12-30"))
        doc["data"][0]["values"]*=2
        self.assertIsNone(a.fb_window(doc,"page_daily_follows_unique","2026-12-31","2027-01-01"))
    def test_flow_never_guess_labels(self):
        self.assertEqual(a.ig_flow(flow({"FOLLOW":8,"UNFOLLOW":0})),{"follows":8,"unfollows":0})
        self.assertEqual(a.ig_flow(flow({"FOLLOWER":8,"NON_FOLLOWER":1})),{})
        self.assertEqual(a.ig_flow(flow({"FOLLOW":8})),{})
    def test_no_rewrite_and_year_boundary(self):
        before={"schema_version":1,"source":"Meta Graph API","observations":[]}
        obs={"date":"2027-01-01","captured_at":"2027-01-01T10:47:00-03:00","api_version":"v26.0","requested_since":"2026-12-31","requested_until":"2027-01-01","networks":{"facebook":{"insights":{},"followers_count":0}}}
        after=a.merge(before,obs)
        self.assertEqual(len(before["observations"]),0)
        self.assertEqual(a.merge(after,{**obs,"networks":{"instagram":{"insights":{},"followers_count":2}}}),after)
        self.assertEqual(a.merge(after,{**obs,"networks":{}}),after)
        bad={**obs,"networks":{"facebook":{"insights":{},"followers_count":False}}}
        with self.assertRaises(Exception): a.merge(before,bad)
    def test_bounded_real_shapes_mocked(self):
        class Response:
            status_code=200
            def __init__(self,obj): self.obj=obj
            def json(self): return self.obj
        class Session:
            def __init__(self): self.calls=0
            def get(self,url,params,headers,timeout,allow_redirects):
                self.calls+=1
                assert not allow_redirects and "access_token" not in params
                m=params.get("metric")
                if not m: return Response({"followers_count":10,"instagram_business_account":{"id":"456"}})
                if m=="follows_and_unfollows": return Response(flow({"FOLLOWER":1,"NON_FOLLOWER":2}))
                if m in a.FB_METRICS: return Response(entry(m,values=[{"end_time":"2027-01-01T07:00:00Z","value":0}]))
                return Response(entry(m,total_value={"value":0}))
        s=Session()
        x=a.collect(s,"v26.0","https://graph.facebook.com/v26.0","123","fake",dt.datetime(2027,1,1,10,47,tzinfo=a.BRT))
        self.assertEqual(s.calls,14)
        self.assertEqual(x["networks"]["facebook"]["followers_count"],10)
        self.assertNotIn("flows",x["networks"]["instagram"])
        a.validate({"schema_version":1,"source":"Meta Graph API","observations":[x]})


# ---- Regression tests: completeness, windows, multi-value responses, paging ----
import contextlib,copy,io,json
NOW=dt.datetime(2026,12,20,10,47,tzinfo=a.BRT)          # 13:47Z
SINCE,UNTIL="2026-12-19","2026-12-20"
def bucket(end,value): return {"end_time":end,"value":value}
def series(name,*buckets,**extra): return {"data":[{"name":name,"period":"day","values":list(buckets)}],**extra}
# Meta day buckets close at 08:00Z; the one ending on the 21st is still open at NOW.
DONE19,DONE20,OPEN21="2026-12-19T08:00:00+0000","2026-12-20T08:00:00+0000","2026-12-21T08:00:00+0000"

class Response:
    def __init__(self,obj,status=200): self.obj,self.status_code=obj,status
    def json(self):
        if isinstance(self.obj,Exception): raise self.obj
        return self.obj
class Session:
    """Mock Graph API. `plan` maps a metric name (or 'account'/'profile') to a document, (document,status) or an Exception."""
    def __init__(self,plan=None,default="valid"):
        self.plan,self.default,self.calls,self.params=plan or {},default,0,[]
    def get(self,url,params,headers,timeout,allow_redirects):
        self.calls+=1; self.params.append(dict(params))
        assert not allow_redirects and "access_token" not in params and headers["Authorization"].startswith("Bearer ")
        m=params.get("metric") or ("profile" if url.endswith("/456") else "account")
        item=self.plan.get(m)
        if item is None and self.default=="valid": item=self.valid(m,params)
        if item is None: item={"data":[]}
        if isinstance(item,tuple): return Response(*item)
        return Response(item)
    @staticmethod
    def valid(m,params):
        if m=="account": return {"followers_count":10,"instagram_business_account":{"id":"456"}}
        if m=="profile": return {"followers_count":20}
        if m=="follows_and_unfollows": return flow({"FOLLOW":3,"UNFOLLOW":1})
        if m in a.FB_METRICS: return series(m,bucket(DONE19,5),bucket(DONE20,7),bucket(OPEN21,1))
        return entry(m,total_value={"value":0})
def run(plan=None,default="valid"):
    s=Session(plan,default); out=io.StringIO()
    with contextlib.redirect_stdout(out):
        obs=a.collect(s,"v26.0","https://graph.facebook.com/v26.0","123","fake-token",NOW)
    return obs,s,out.getvalue()
def doc_with(*obs): return {"schema_version":1,"source":"Meta Graph API","observations":list(obs)}

class WindowAndSeriesTests(unittest.TestCase):
    def test_multi_day_response_selects_latest_complete_bucket(self):
        # Before the fix a window with more than one daily bucket discarded the metric.
        doc=series("page_media_view",bucket(DONE19,5),bucket(DONE20,7),bucket(OPEN21,99))
        self.assertEqual(a.fb_window(doc,"page_media_view",SINCE,UNTIL,NOW),{"value":7,"end_time":"2026-12-20T08:00:00+00:00"})
    def test_open_bucket_is_never_stored(self):
        doc=series("page_media_view",bucket(OPEN21,99))
        o=a.fb_outcome(doc,"page_media_view",SINCE,UNTIL,NOW)
        self.assertEqual((o["status"],o["reason"]),(a.NO_DATA,"only_open_bucket"))
    def test_legitimate_zero_is_kept_and_null_is_not_zero(self):
        self.assertEqual(a.fb_window(series("m",bucket(DONE20,0)),"m",SINCE,UNTIL,NOW)["value"],0)
        o=a.fb_outcome(series("m",bucket(DONE20,None)),"m",SINCE,UNTIL,NOW)
        self.assertEqual(o["status"],a.NO_DATA); self.assertIsNone(o["value"])
        o=a.fb_outcome(series("m",bucket(DONE19,None),bucket(DONE20,4)),"m",SINCE,UNTIL,NOW)
        self.assertEqual(o["value"]["value"],4)
    def test_invalid_dates_and_values_are_rejected_with_reason(self):
        cases={"invalid_end_time":series("m",bucket("not-a-date",1)),
               "invalid_end_time ":series("m",bucket("2026-12-20T08:00:00",1)),   # naive timestamp
               "duplicate_end_time":series("m",bucket(DONE20,1),bucket(DONE20,2)),
               "outside_window":series("m",bucket("2026-12-10T08:00:00+0000",3)),
               "value_not_counter":series("m",bucket(DONE20,-1)),
               "malformed_value":{"data":[{"name":"m","period":"day","values":["x"]}]}}
        for reason,doc in cases.items():
            o=a.fb_outcome(doc,"m",SINCE,UNTIL,NOW)
            self.assertEqual((o["status"],o["reason"]),(a.VALIDATION,reason.strip()),reason)
        for bad in ("1",True,1.5):
            self.assertEqual(a.fb_outcome(series("m",bucket(DONE20,bad)),"m",SINCE,UNTIL,NOW)["reason"],"value_not_counter")
    def test_year_boundary_selects_by_brt_civil_date(self):
        now=dt.datetime(2027,1,1,10,47,tzinfo=a.BRT)
        doc=series("m",bucket("2026-12-31T08:00:00+0000",2),bucket("2027-01-01T08:00:00+0000",3))
        self.assertEqual(a.fb_window(doc,"m","2026-12-31","2027-01-01",now)["value"],3)
    def test_paging(self):
        nxt={"next":"https://graph.facebook.com/x?access_token=SECRET"}
        # newest bucket is the window's last day: a later page could only hold open buckets
        self.assertEqual(a.fb_window(series("m",bucket(DONE19,5),bucket(DONE20,7),paging=nxt),"m",SINCE,UNTIL,NOW)["value"],7)
        # newest bucket is older than the window end: a later page may hold a newer complete one
        o=a.fb_outcome(series("m",bucket(DONE19,5),paging=nxt),"m",SINCE,UNTIL,NOW)
        self.assertEqual((o["status"],o["reason"]),(a.VALIDATION,"paging_incomplete"))
    def test_instagram_total_value_with_paging_next(self):
        doc=entry("reach",total_value={"value":12}); doc["paging"]={"next":"https://graph.facebook.com/x"}
        self.assertEqual(a.total_value(doc,"reach"),12)   # old code rejected any paging.next
        self.assertEqual(a.total_value({**entry("reach",total_value={"value":0}),"paging":{"next":"u"}},"reach"),0)
    def test_scalar_problems_have_distinct_statuses(self):
        self.assertEqual(a.total_outcome({"data":[]},"reach")["status"],a.NO_DATA)
        self.assertEqual(a.total_outcome(entry("reach",total_value={}),"reach")["status"],a.NO_DATA)
        self.assertEqual(a.total_outcome(entry("reach",total_value={"value":"1"}),"reach")["reason"],"value_not_counter")
        self.assertEqual(a.total_outcome({"data":[{"name":"reach","period":"day","total_value":{"value":1}}]*2},"reach")["reason"],"multiple_entries")
        self.assertEqual(a.total_outcome({"data":[{"name":"views","period":"day"}]},"reach")["reason"],"metric_not_in_response")
        self.assertEqual(a.total_outcome({"data":[{"name":"reach","period":"week","total_value":{"value":1}}]},"reach")["reason"],"period_mismatch")
        self.assertEqual(a.total_outcome([],"reach")["reason"],"malformed_document")
    def test_error_classification(self):
        err=lambda c,**kw:{"error":{"code":c,"message":"SECRET TEXT",**kw}} if c else {}
        for http,code,status in [(403,10,a.PERMISSION),(400,190,a.PERMISSION),(400,102,a.PERMISSION),(400,200,a.PERMISSION),(401,None,a.PERMISSION),
                                 (400,100,a.REQUEST_ERROR),(400,None,a.REQUEST_ERROR),(404,None,a.REQUEST_ERROR),
                                 (429,4,a.COMMUNICATION),(400,613,a.COMMUNICATION),(400,17,a.COMMUNICATION),(500,None,a.COMMUNICATION)]:
            o=a.classify_error(http,err(code))
            self.assertEqual(o["status"],status,(http,code))
            self.assertRegex(o["reason"],S.REASON); self.assertNotIn("SECRET",o["reason"])
    def test_code_100_is_not_attributed_without_evidence(self):
        # 100 / HTTP 400 can be an invalid parameter: it is a rejected request, not an "unsupported metric".
        self.assertEqual(a.classify_error(400,{"error":{"code":100,"message":"Invalid parameter"}})["status"],a.REQUEST_ERROR)
        self.assertEqual(a.classify_error(400,{"error":{"code":100,"message":"(#100) The value must be a valid insights metric"}}),
                         {"value":None,"status":a.UNSUPPORTED,"reason":"invalid_metric_meta_100"})
        o=a.classify_error(400,{"error":{"code":100,"error_subcode":2108006,"message":"x"}})
        self.assertEqual((o["status"],o["reason"]),(a.REQUEST_ERROR,"meta_100_sub_2108006"))
        for bad in ("x",-1,True,10**12):
            self.assertEqual(a.classify_error(400,{"error":{"code":100,"error_subcode":bad}})["reason"],"meta_100")   # sub-codes must be sane integers

class CollectionTests(unittest.TestCase):
    def test_complete_collection_and_budget(self):
        obs,s,out=run()
        self.assertEqual(s.calls,14)                        # request budget unchanged
        self.assertEqual(obs["collection"]["status"],"complete")
        fb=obs["networks"]["facebook"]
        self.assertEqual(fb["insights"]["page_media_view"],{"value":7,"end_time":"2026-12-20T08:00:00+00:00"})
        self.assertEqual(obs["networks"]["instagram"]["insights"]["reach"],{"value":0})   # legitimate zero
        self.assertTrue(all(c["status"]=="ok" for k,c in fb["coverage"].items()))
        a.validate(doc_with(obs))
    def test_followers_only_is_not_reported_as_complete(self):
        # The production symptom: every Insights call answered but nothing was stored.
        obs,s,out=run({m:{"data":[]} for m in a.FB_METRICS+a.IG_METRICS})
        self.assertEqual(obs["collection"]["status"],"no_data_available")
        for net in a.NETWORKS:
            self.assertEqual(obs["networks"][net]["insights"],{})
            self.assertEqual(obs["collection"]["networks"][net]["status"],"no_data_available")
            self.assertEqual(obs["collection"]["networks"][net]["observed"],1)
        self.assertIn("::warning::",out)
        self.assertEqual(obs["networks"]["facebook"]["coverage"]["page_media_view"],{"status":a.NO_DATA,"reason":"empty_data"})
        a.validate(doc_with(obs))
    def test_partial_collection_records_each_problem(self):
        plan={"page_media_view":({"error":{"code":10}},403),"page_views_total":({"error":{"code":100,"message":"Invalid parameter"}},400),
              "reach":{"data":[{"name":"reach","period":"day","total_value":{"value":"x"}}]},
              "views":RuntimeError("boom"),"accounts_engaged":({"error":{"code":4}},429)}
        plan["views"]=ValueError("not json")
        obs,s,out=run(plan)
        self.assertEqual(obs["collection"]["status"],"partial")
        fb,ig=obs["networks"]["facebook"]["coverage"],obs["networks"]["instagram"]["coverage"]
        self.assertEqual(fb["page_media_view"]["status"],a.PERMISSION)
        self.assertEqual(fb["page_views_total"],{"status":a.REQUEST_ERROR,"reason":"meta_100"})
        self.assertEqual(ig["reach"]["status"],a.VALIDATION)
        self.assertEqual(ig["views"],{"status":a.COMMUNICATION,"reason":"transport_or_json"})
        self.assertEqual(ig["accounts_engaged"]["status"],a.COMMUNICATION)
        self.assertNotIn("page_media_view",obs["networks"]["facebook"]["insights"])
        self.assertIn("page_post_engagements",obs["networks"]["facebook"]["insights"])
        a.validate(doc_with(obs))
    def test_followers_flow_provisional_does_not_block_completeness(self):
        obs,s,out=run({"follows_and_unfollows":flow({"FOLLOWER":8,"NON_FOLLOWER":1})})
        self.assertEqual(obs["collection"]["status"],"complete")
        self.assertEqual(obs["networks"]["instagram"]["coverage"]["follows_and_unfollows"],{"status":a.UNSUPPORTED,"reason":"labels_not_events"})
        self.assertNotIn("flows",obs["networks"]["instagram"])
    def test_account_failure_keeps_every_diagnosis_and_stores_no_value(self):
        obs,s,out=run({"account":({"error":{"code":190}},401)},default="empty")
        self.assertFalse(a.has_value(obs["networks"]))     # nothing to publish ...
        fb,ig=obs["networks"]["facebook"],obs["networks"]["instagram"]
        self.assertEqual(fb["coverage"]["followers_count"],{"status":a.PERMISSION,"reason":"meta_190"})   # ... but the reasons are kept
        self.assertEqual(ig["coverage"]["reach"],{"status":a.NOT_EXECUTED,"reason":"account_lookup_failed"})
        self.assertEqual(ig["coverage"]["network"],{"status":a.PERMISSION,"reason":"account_lookup_failed"})
        self.assertEqual(s.calls,7)                       # Instagram calls are not spent without an account id
        self.assertEqual(obs["collection"]["status"],"no_data_available")
    def test_instagram_account_not_linked_is_distinct_from_a_failed_lookup(self):
        obs,s,out=run({"account":{"followers_count":10}})
        ig=obs["networks"]["instagram"]
        self.assertEqual(ig["coverage"]["network"],{"status":a.ACCOUNT_UNAVAILABLE,"reason":"no_instagram_account"})
        self.assertTrue(all(c["status"]==a.NOT_EXECUTED and c["reason"]=="account_id_unavailable" for k,c in ig["coverage"].items() if k!="network"))
        self.assertEqual(obs["collection"]["status"],"partial")           # Facebook is still observed
        a.validate(doc_with(obs))
    def test_whole_instagram_network_refused_keeps_network_and_metric_reasons(self):
        refused=({"error":{"code":10,"message":"SECRET"}},403)
        plan={"profile":refused,**{m:refused for m in a.IG_METRICS},"follows_and_unfollows":refused}
        obs,s,out=run(plan)
        ig=obs["networks"]["instagram"]
        self.assertEqual(ig["insights"],{}); self.assertNotIn("followers_count",ig)
        self.assertEqual(ig["coverage"]["network"],{"status":a.PERMISSION,"reason":"all_items"})
        self.assertTrue(all(c["status"]==a.PERMISSION for k,c in ig["coverage"].items()))
        self.assertEqual(obs["collection"]["networks"]["instagram"]["status"],"no_data_available")
        self.assertEqual(obs["collection"]["status"],"partial")
        a.validate(doc_with(obs)); self.assertNotIn("SECRET",out+json.dumps(obs))
    def test_mixed_failures_are_summarised_by_priority(self):
        plan={"profile":({"error":{"code":4}},429),"reach":{"data":[]},"views":({"error":{"code":100}},400),"accounts_engaged":{"data":[{"name":"x"}]},
              "profile_links_taps":({"error":{"code":10}},403),"total_interactions":{"data":[]},"follows_and_unfollows":{"data":[]}}
        obs,s,out=run(plan)
        self.assertEqual(obs["networks"]["instagram"]["coverage"]["network"],{"status":a.PERMISSION,"reason":"mixed_items"})
    def test_latest_bucket_null_does_not_fall_back_to_an_older_value(self):
        doc=series("page_media_view",bucket(DONE19,5),bucket(DONE20,None))
        o=a.fb_outcome(doc,"page_media_view",SINCE,UNTIL,NOW)
        self.assertEqual((o["status"],o["reason"],o["value"]),(a.NO_DATA,"latest_bucket_null",None))
        self.assertEqual(o["last_valid"],{"value":5,"end_time":"2026-12-19T08:00:00+00:00","lag_days":1})
        obs,s,out=run({"page_media_view":doc})
        fb=obs["networks"]["facebook"]
        self.assertNotIn("page_media_view",fb["insights"])                      # never stored as the current value
        self.assertEqual(fb["coverage"]["page_media_view"]["last_valid"]["value"],5)
        self.assertEqual(obs["collection"]["status"],"partial")
        a.validate(doc_with(obs))
    def test_requested_period_missing_is_lagged_not_current(self):
        o=a.fb_outcome(series("m",bucket(DONE19,5)),"m",SINCE,UNTIL,NOW)
        self.assertEqual((o["status"],o["reason"]),(a.NO_DATA,"requested_period_missing"))
        self.assertEqual(o["last_valid"]["lag_days"],1)
        o=a.fb_outcome(series("m",bucket(DONE19,None)),"m",SINCE,UNTIL,NOW)
        self.assertNotIn("last_valid",o)                                        # nothing valid to keep
    def test_instagram_window_is_one_closed_civil_day_in_brt(self):
        start,end=a.ig_window(NOW)
        self.assertEqual((start.isoformat(),end.isoformat()),("2026-12-19T00:00:00-03:00","2026-12-19T23:59:59-03:00"))
        self.assertEqual(int(end.timestamp())-int(start.timestamp()),86399)
        y,_=a.ig_window(dt.datetime(2027,1,1,10,47,tzinfo=a.BRT)); self.assertEqual(y.date().isoformat(),"2026-12-31")
    def test_logs_and_storage_never_contain_secrets_or_payloads(self):
        plan={"account":{"followers_count":10,"instagram_business_account":{"id":"456"},"note":"PAYLOAD-MARK"},
              "reach":({"error":{"code":100,"message":"PAYLOAD-MARK https://graph.facebook.com/?access_token=SECRET"}},400),
              "page_media_view":series("page_media_view",bucket(DONE20,3),paging={"next":"https://graph.facebook.com/?access_token=SECRET"})}
        obs,s,out=run(plan)
        text=out+json.dumps(obs)
        for forbidden in ("SECRET","PAYLOAD-MARK","fake-token","access_token","Bearer","https://"): self.assertNotIn(forbidden,text)
        for p in s.params: self.assertNotIn("access_token",p)
    def test_requested_windows(self):
        obs,s,out=run()
        self.assertEqual((obs["requested_since"],obs["requested_until"]),(SINCE,UNTIL))
        start,end=a.ig_window(NOW)
        ig=[p for p in s.params if p.get("metric_type")=="total_value"]
        self.assertEqual(len(ig),6)
        self.assertTrue(all((p["since"],p["until"])==(int(start.timestamp()),int(end.timestamp())) for p in ig))
        fb=[p for p in s.params if p.get("metric") in a.FB_METRICS]
        self.assertTrue(all((p["since"],p["until"])==(SINCE,UNTIL) for p in fb))
        self.assertEqual(obs["reference"]["instagram"],"requested_window_unconfirmed")   # the response does not state its window

class HistoryAndSchemaTests(unittest.TestCase):
    LEGACY={"api_version":"v26.0","captured_at":"2026-12-19T14:56:51-03:00","date":"2026-12-19","networks":{"facebook":{"followers_count":1,"insights":{}},"instagram":{"followers_count":2,"insights":{}}},"requested_since":"2026-12-18","requested_until":"2026-12-19"}
    def test_legacy_observations_remain_valid_and_untouched(self):
        before=doc_with(copy.deepcopy(self.LEGACY)); frozen=copy.deepcopy(before)
        new,_,_=run()
        after=a.merge(before,new)
        self.assertEqual(after["observations"][0],self.LEGACY); self.assertEqual(before,frozen)
        self.assertEqual(len(after["observations"]),2); self.assertNotIn("collection",after["observations"][0])
    def test_real_history_file_validates(self):
        path=pathlib.Path(__file__).resolve().parents[1]/"dados"/"contas.json"
        a.validate(json.loads(path.read_text(encoding="utf-8")))
    def test_coverage_must_match_stored_values(self):
        obs,_,_=run(); good=doc_with(obs)
        a.validate(good)
        bad=copy.deepcopy(good); bad["observations"][0]["networks"]["facebook"]["coverage"]["page_media_view"]={"status":a.NO_DATA,"reason":"empty_data"}
        with self.assertRaises(Exception): a.validate(bad)               # value stored but marked as missing
        bad=copy.deepcopy(good); del bad["observations"][0]["networks"]["facebook"]["insights"]["page_media_view"]
        with self.assertRaises(Exception): a.validate(bad)               # marked ok without a value
        bad=copy.deepcopy(good); bad["observations"][0]["collection"]["status"]="partial"
        with self.assertRaises(Exception): a.validate(bad)               # summary must be derived
        bad=copy.deepcopy(good); bad["observations"][0]["networks"]["facebook"]["coverage"]["page_media_view"]={"status":a.NO_DATA,"reason":"https://x"}
        with self.assertRaises(Exception): a.validate(bad)               # reasons are fixed codes
        bad=copy.deepcopy(good); bad["observations"][0]["networks"]["facebook"]["insights"]["page_media_view"]["end_time"]="2026-12-21T08:00:00+00:00"
        with self.assertRaises(Exception): a.validate(bad)               # no bucket open at capture time
    def test_followers_only_observation_summarised_as_no_data(self):
        obs,_,_=run({m:{"data":[]} for m in a.FB_METRICS+a.IG_METRICS})
        self.assertEqual(S.summarize("facebook",obs["networks"]["facebook"]),{"status":"no_data_available","expected":7,"observed":1})
if __name__=="__main__": unittest.main()
