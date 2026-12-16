import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
from account_metric_quality import counter,extract_day_value,merge_series,recalculate_content,series_observations

class AccountQualityTests(unittest.TestCase):
    def test_empty_invalid_and_other_day(self):
        for x in (None,True,"0",-1,0.5,2**53):
            self.assertIsNone(counter(x))
        self.assertEqual(counter(0),0)
        self.assertIsNone(extract_day_value({},'2026-12-16'))
        self.assertIsNone(extract_day_value({'values':[{'end_time':'2026-12-15T15:00:00Z','value':42}]},'2026-12-16'))
        for x in ({},{'value':None},{'value':False}):
            self.assertIsNone(extract_day_value({'values':[{'end_time':'2026-12-16T15:00:00Z',**x}]},'2026-12-16'))
    def test_brasilia_boundary_and_conflicts(self):
        entry={'end_time':'2027-01-01T02:30:00Z','value':0}
        self.assertEqual(extract_day_value({'values':[entry]},'2026-12-31'),0)
        self.assertIsNone(extract_day_value({'values':[entry]},'2027-01-01'))
        self.assertEqual(series_observations([entry,{**entry,'value':3}]),{})
    def test_missing_never_erases_and_zero_is_observed(self):
        a={'2026-12-15':10}
        self.assertEqual(merge_series(a,{'2026-12-15':None,'2026-12-16':0}),1)
        self.assertEqual(a,{'2026-12-15':10,'2026-12-16':0})
    def test_summary_new_year_and_preserve_consolidated(self):
        d={'series':{'facebook':{'publicacoes':{'2026-09-30':8,'2027-01-01':0}}},'conteudo':{'2026':{'facebook':[None,None,{'feed':99},None]}}}
        recalculate_content(d,'2026',3)
        self.assertEqual(d['conteudo']['2026']['facebook'][2]['feed'],99)
        recalculate_content(d,'2027',1)
        r=d['conteudo']['2027']['facebook'][0]
        self.assertEqual(r['feed'],0)
        self.assertEqual(r['feed_observed_days'],1)
        self.assertIsNone(r['stories'])
        self.assertIsNone(r['alcance'])
        self.assertTrue(r['observed_only'])

class AuditTests(unittest.TestCase):
    def test_audit_does_not_mix_inventory_or_zero(self):
        import tempfile,json
        from audit_missing_metrics import audit
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            for p,obj in (
                ('dados/metricas.json',{'atualizado':'2026-12-01','series':{'facebook':{'visualizacoes':{'2026-12-01':0,'2026-12-02':None}}}}),
                ('dados/posts.json',{'atualizado':'2026-12-02','facebook':[{'id':'1','data':'2026-12-01','views':0},{'id':'2','data':'2026-12-02','views':3}]}),
                ('historico/data/metricool-publicacoes-2026-q4.json',{'records':{'facebook':[{'id':'1','date':'2026-12-01','metrics':{}},{'id':'2','date':'2026-12-01','metrics':{}}]}})):
                f=root/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(json.dumps(obj))
            r=audit(root,2026,4)
            self.assertEqual(r['account_series']['facebook']['visualizacoes']['zero'],1)
            self.assertEqual(r['account_series']['facebook']['visualizacoes']['missing'],1)
            self.assertEqual(r['metricool_inventory']['facebook_direct_matches']['views'],1)
            self.assertEqual(r['metricool_inventory']['groups']['facebook']['metrics']['views']['missing'],2)
if __name__=='__main__': unittest.main()
