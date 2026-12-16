import pathlib,sys,datetime as dt,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import account_observations as a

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
if __name__=="__main__": unittest.main()
