import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import rgi_snapshot as R

class MetaFallbackTest(unittest.TestCase):
    def test_rgi_uses_only_missing_network_quarter_and_preserves_unknown_format(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(R,'compile_stories',return_value=[]), patch.object(R,'compile_facebook_stories',return_value=[]):
            root=pathlib.Path(tmp)
            data=root/'historico/data';data.mkdir(parents=True)
            (root/'dados').mkdir()
            def put(p,d):p.write_text(json.dumps(d),encoding='utf-8')
            put(data/'manifest.json',{'periods':['2026 Q3'],'source':{'sha256':'test'}})
            for group in R.GROUPS:put(data/(group+'.json'),{'schema_version':1,'source_sha256':'test','records':[]})
            row={'id':'m1','date':'2027-01-01','year':2027,'quarter':1,'network':'instagram','group':'instagram-posts','format':'image'}
            put(data/'metricool-publicacoes-2027-q1.json',{'schema_version':1,'source':'Metricool','start':'2027-01-01','end':'2027-01-02','collected_on':'2027-01-02','records':{'facebook':[],'instagram-posts':[row]}})
            put(root/'dados/posts.json',{'atualizado':'2027-01-03','facebook':[{'id':'1_1','data':'2027-01-01'},{'id':'1_2','data':'2026-09-30'}],'instagram':[{'id':'123','data':'2027-01-01','tipo':'IMAGE'},{'id':'124','data':'2027-01-02','tipo':'STORY'}]})
            summary=next(s for s in R.compile_all(root) if s['ano']==2027)
            self.assertEqual({(r['rede'],r['fonte'],r['formato'],r['quantidade']) for r in summary['registros']},{('facebook','meta_posts','unknown',1),('instagram','metricool','image',1)})
            self.assertTrue(any(c['fonte']=='meta_posts' and c['situacao']=='parcial' for c in summary['cobertura']))

if __name__=='__main__':unittest.main()
