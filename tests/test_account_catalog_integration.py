"""Coletor (#62) x catálogo/Status (#63): a completude do catálogo coincide com a cobertura gravada. Só roda com ambos."""
import pathlib,sys,unittest,datetime as dt
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import account_observations as a
import gerar_catalogo as g
import test_account_observations as T

NOW=dt.datetime(2026,12,21,10,47,tzinfo=a.BRT)
END="2026-12-21T08:00:00+0000"
FB_OK={m:T.series(m,T.bucket("2026-12-20T08:00:00+0000",1),T.bucket(END,0)) for m in a.FB_METRICS}
def run(plan):
    import io,contextlib
    s=T.Session({**FB_OK,**plan}); out=io.StringIO()
    with contextlib.redirect_stdout(out): obs=a.collect(s,"v26.0","https://graph.facebook.com/v26.0","123","fake",NOW)
    return obs
REFUSED=({"error":{"code":10}},403)

@unittest.skipUnless(hasattr(g,"cobertura_contas"),"catálogo sem cobertura_contas (PR #63 ausente)")
class Coerencia(unittest.TestCase):
    CASES={
     "completa (zeros legítimos)":{},
     "só seguidores (respostas vazias)":{m:{"data":[]} for m in a.FB_METRICS+a.IG_METRICS},
     "Instagram inteiro recusado":{"profile":REFUSED,**{m:REFUSED for m in a.IG_METRICS},"follows_and_unfollows":REFUSED},
     "falha ao localizar a conta":{"account":({"error":{"code":190}},401)},
     "conta do Instagram não vinculada":{"account":{"followers_count":10}},
     "último bucket nulo":{"page_media_view":T.series("page_media_view",T.bucket("2026-12-20T08:00:00+0000",5),T.bucket(END,None))},
     "bucket do período ausente":{"page_views_total":T.series("page_views_total",T.bucket("2026-12-20T08:00:00+0000",5))},
     "requisição recusada e erro transitório":{"reach":({"error":{"code":100}},400),"views":({"error":{"code":4}},429)},
    }
    def test_catalogo_coincide_com_a_cobertura_do_coletor(self):
        for name,plan in self.CASES.items():
            obs=run(plan)
            if not a.has_value(obs["networks"]):   # nada a publicar; o diagnóstico existe só no log
                continue
            hist={"schema_version":1,"source":"Meta Graph API","observations":[obs]}
            a.validate(hist)
            c=g.cobertura_contas(hist)
            self.assertEqual(c["origem"],"registrada",name); self.assertNotIn("inconsistencias",c,name)
            self.assertEqual(c["status"],obs["collection"]["status"],name)
            for net in a.NETWORKS:
                self.assertEqual(c["redes"][net]["status"],obs["collection"]["networks"][net]["status"],name+net)
                self.assertEqual(c["redes"][net]["observados"],obs["collection"]["networks"][net]["observed"],name+net)
                cov=obs["networks"][net]["coverage"]
                esperado={x["status"] for k,x in cov.items() if k not in ("network","follows_and_unfollows") and x["status"]!="ok"}
                self.assertEqual(set(c["redes"][net]["problemas"]),esperado,name+net)
                self.assertNotIn("sem_registro",c["redes"][net]["problemas"],name)
    def test_valores_de_periodo_anterior_nunca_chegam_como_completos(self):
        obs=run(self.CASES["último bucket nulo"])
        self.assertNotIn("page_media_view",obs["networks"]["facebook"]["insights"])
        c=g.cobertura_contas({"schema_version":1,"source":"Meta Graph API","observations":[obs]})
        self.assertEqual(c["redes"]["facebook"]["problemas"],{"no_data_available":["page_media_view"]})
if __name__=="__main__": unittest.main()
