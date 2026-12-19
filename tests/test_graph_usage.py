"""Monitoramento do consumo da Graph API: cabecalhos de uso agregados por execucao (offline; nenhuma requisicao real)."""
import contextlib
import copy
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import graph_usage as gu  # noqa: E402
import gerar_catalogo as gc  # noqa: E402
from test_stories import ONE, PAGE, TWO, USER, Response, Session  # noqa: E402

SEGREDOS = ("PRIVATE_TOKEN", "act_999", "123456789012345", "EAAB", "https://", "access_token", "SECRET_BODY")


def app(c=10, cpu=5, t=7):
    return json.dumps({"call_count": c, "total_cputime": cpu, "total_time": t})


def bus(*itens, conta="123456789012345"):
    return json.dumps({conta: [dict(i) for i in itens]})


def uso(tipo="instagram", c=10, cpu=5, t=7, regain=None):
    d = {"type": tipo, "call_count": c, "total_cputime": cpu, "total_time": t}
    if regain is not None:
        d["estimated_time_to_regain_access"] = regain
    return d


class Agregador(unittest.TestCase):
    def novo(self):
        return gu.UsageAggregator(lambda: "2026-12-19T10:00:00+00:00")

    def test_cabecalhos_completos(self):
        a = self.novo()
        a.observe({"X-App-Usage": app(12, 3, 4), "X-Business-Use-Case-Usage": bus(uso("instagram", 20, 9, 8, 0)), "X-Page-Usage": app(1, 2, 3)})
        s = a.summary()
        self.assertEqual((s["schema"], s["respostas"], s["respostas_com_cabecalho"], s["respostas_ilegiveis"]), (1, 1, 1, 0))
        self.assertEqual(s["app"], {"respostas": 1, "call_count_max": 12, "total_cputime_max": 3, "total_time_max": 4})
        self.assertEqual(s["page"]["call_count_max"], 1)
        self.assertEqual(s["business_use_case"]["tipos"]["instagram"],
                         {"respostas": 1, "call_count_max": 20, "total_cputime_max": 9, "total_time_max": 8, "tempo_recuperacao_max_min": 0})
        self.assertEqual(s["observado_em"], "2026-12-19T10:00:00+00:00")

    def test_maximo_entre_respostas_e_categorias_separadas(self):
        a = self.novo()
        for c in (5, 40, 20):
            a.observe({"x-app-usage": app(c, c // 2, 1)})
        a.observe({"x-business-use-case-usage": bus(uso("instagram", 70, 1, 1, 12), uso("pages", 30, 90, 2))})
        s = a.summary()
        self.assertEqual((s["app"]["call_count_max"], s["app"]["total_cputime_max"], s["app"]["respostas"]), (40, 20, 3))
        self.assertEqual(sorted(s["business_use_case"]["tipos"]), ["instagram", "pages"])    # varios casos de uso, separados
        self.assertEqual(s["business_use_case"]["tipos"]["instagram"]["tempo_recuperacao_max_min"], 12)
        self.assertIsNone(s["business_use_case"]["tipos"]["pages"]["tempo_recuperacao_max_min"])   # nao informado = N/D
        self.assertIsNone(s["page"])
        self.assertEqual(s["respostas"], 4)

    def test_cabecalhos_ausentes_sao_nd_nunca_zero(self):
        a = self.novo()
        a.observe({}); a.observe({"Content-Type": "application/json"}); a.observe(None)
        s = a.summary()
        self.assertEqual((s["respostas"], s["respostas_com_cabecalho"], s["respostas_ilegiveis"]), (3, 0, 0))
        self.assertIsNone(s["app"]); self.assertIsNone(s["page"]); self.assertIsNone(s["business_use_case"]); self.assertIsNone(s["observado_em"])

    def test_metrica_ausente_dentro_do_cabecalho_e_nd(self):
        a = self.novo(); a.observe({"x-app-usage": json.dumps({"call_count": 4})})
        self.assertEqual(a.summary()["app"], {"respostas": 1, "call_count_max": 4, "total_cputime_max": None, "total_time_max": None})

    def test_valores_zerados_legitimos_continuam_zero(self):
        a = self.novo(); a.observe({"x-app-usage": app(0, 0, 0), "x-business-use-case-usage": bus(uso("instagram", 0, 0, 0, 0))})
        s = a.summary()
        self.assertEqual((s["app"]["call_count_max"], s["app"]["total_time_max"]), (0, 0))
        self.assertEqual(s["business_use_case"]["tipos"]["instagram"]["call_count_max"], 0)
        self.assertIsNotNone(s["observado_em"])

    def test_json_invalido_ou_estrutura_inesperada_nao_levanta_nem_vira_zero(self):
        a = self.novo()
        for h in ({"x-app-usage": "{nao-json"}, {"x-app-usage": "[1,2]"}, {"x-business-use-case-usage": "{}"},
                  {"x-business-use-case-usage": '{"1": "texto"}'}, {"x-page-usage": "null"}, {"x-app-usage": "\x00" * 10},
                  {"x-app-usage": "[" * 100000}):
            a.observe(h)
        s = a.summary()
        self.assertEqual((s["respostas"], s["respostas_com_cabecalho"], s["respostas_ilegiveis"]), (7, 0, 7))
        self.assertIsNone(s["app"]); self.assertIsNone(s["business_use_case"])

    def test_valores_invalidos_sao_descartados(self):
        a = self.novo()
        a.observe({"x-app-usage": json.dumps({"call_count": -3, "total_cputime": "80", "total_time": True})})
        a.observe({"x-app-usage": '{"call_count": NaN, "total_cputime": 1e999, "total_time": 99999999}'})
        s = a.summary()["app"]
        self.assertEqual((s["call_count_max"], s["total_cputime_max"], s["total_time_max"]), (None, None, None))

    def test_cabecalho_nao_textual_ou_mapeamento_estranho_nao_quebra(self):
        class Estranho:
            def get(self, *_): return object()
            def __iter__(self): raise RuntimeError("falha")
        a = self.novo(); a.observe(Estranho()); a.observe({"x-app-usage": 5}); a.observe(12)
        self.assertEqual(a.summary()["respostas_com_cabecalho"], 0)

    def test_consumo_elevado_e_preservado(self):
        a = self.novo(); a.observe({"x-app-usage": app(95, 100, 87)})
        s = a.summary()["app"]
        self.assertEqual((s["call_count_max"], s["total_cputime_max"], s["total_time_max"]), (95, 100, 87))

    def test_nenhuma_informacao_sensivel_e_gravada(self):
        a = self.novo()
        a.observe({"x-business-use-case-usage": bus(uso("instagram", 5, 5, 5), {"type": "act_999 EAAB https://x?access_token=PRIVATE_TOKEN", "call_count": 1}, conta="act_999"),
                   "x-app-usage": json.dumps({"call_count": 1, "app_id": "123456789012345", "access_token": "PRIVATE_TOKEN"}),
                   "authorization": "Bearer PRIVATE_TOKEN", "set-cookie": "SECRET_BODY"})
        txt = json.dumps(a.summary())
        for segredo in SEGREDOS:
            self.assertNotIn(segredo, txt)
        self.assertIn("outro", json.loads(txt)["business_use_case"]["tipos"])    # tipo fora do padrao seguro vira "outro"

    def test_limite_de_tipos_distintos(self):
        a = self.novo()
        a.observe({"x-business-use-case-usage": bus(*[uso("t%02d" % i, i) for i in range(40)])})
        self.assertLessEqual(len(a.summary()["business_use_case"]["tipos"]), gu.MAX_TIPOS + 1)


class Coletor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("update_stories", ROOT / "scripts" / "update_stories.py")
        cls.m = importlib.util.module_from_spec(spec); spec.loader.exec_module(cls.m)

    def setUp(self):
        self.stack = contextlib.ExitStack(); self.addCleanup(self.stack.close)
        self.stack.enter_context(patch("requests.sessions.Session.request", side_effect=AssertionError("HTTP forbidden")))
        self.stack.enter_context(patch("socket.socket.connect", side_effect=AssertionError("Socket forbidden")))
        self.out = io.StringIO(); self.stack.enter_context(contextlib.redirect_stdout(self.out)); self.stack.enter_context(contextlib.redirect_stderr(self.out))
        self.zone = ZoneInfo("America/Sao_Paulo")
        self.stack.enter_context(patch.object(self.m, "utc_now", side_effect=iter_now()))

    def resp(self, url, kwargs, headers=None):
        path = url.removeprefix(self.m.BASE_URL + "/")
        if path == PAGE:
            r = Response({"instagram_business_account": {"id": USER}})
        elif path == USER + "/stories":
            r = Response({"data": [{"id": ONE, "timestamp": "2026-11-12T04:00:00+0000"}, {"id": TWO, "timestamp": "2026-11-12T05:00:00+0000"}]})
        else:
            m = kwargs["params"]["metric"]
            r = Response({"data": [{"name": m, "period": "lifetime", "values": [{"value": 10}]}]})
        if headers is not None:
            r.headers = headers
        return r

    def coletar(self, headers=None, data=None, **kw):
        sess = Session(lambda u, k: self.resp(u, k, headers))
        client = self.m.Client(sess, "PRIVATE_TOKEN", 100)
        res, run = self.m.collect(data or self.m.empty_document(), client, PAGE, self.zone, 5)
        return res, run, sess

    def test_cabecalhos_completos_viram_meta_usage_sem_requisicao_adicional(self):
        h = {"X-App-Usage": app(33, 12, 9), "X-Business-Use-Case-Usage": bus(uso("instagram", 41, 20, 10, 0))}
        res, run, sess = self.coletar(h)
        self.assertEqual(len(sess.calls), run["requests_used"])           # exatamente as requisicoes da coleta; nada a mais
        mu = run["meta_usage"]
        self.assertEqual(mu["respostas"], run["requests_used"]); self.assertEqual(mu["respostas_com_cabecalho"], run["requests_used"])
        self.assertEqual(mu["app"]["call_count_max"], 33); self.assertEqual(mu["business_use_case"]["tipos"]["instagram"]["call_count_max"], 41)
        self.assertEqual(res["runs"][-1]["meta_usage"], mu)
        self.assertEqual(run["status"], "complete")

    def test_sem_cabecalhos_coleta_valida_continua_com_nd(self):
        res, run, sess = self.coletar(None)
        self.assertEqual(run["status"], "complete")
        mu = run["meta_usage"]
        self.assertEqual((mu["respostas_com_cabecalho"], mu["app"], mu["business_use_case"], mu["page"]), (0, None, None, None))
        self.m.validate_document(res, self.zone)

    def test_cabecalhos_ilegiveis_nao_interrompem_a_coleta(self):
        res, run, sess = self.coletar({"X-App-Usage": "{quebrado", "X-Business-Use-Case-Usage": "\ufffd"})
        self.assertEqual(run["status"], "complete")
        self.assertEqual(run["meta_usage"]["respostas_ilegiveis"], run["meta_usage"]["respostas"])
        self.assertIsNone(run["meta_usage"]["app"])

    def test_falha_do_monitoramento_nao_interrompe_a_coleta(self):
        with patch.object(self.m.graph_usage.UsageAggregator, "summary", side_effect=RuntimeError("falha")):
            res, run, _ = self.coletar({"X-App-Usage": app()})
        self.assertEqual(run["status"], "complete"); self.assertNotIn("meta_usage", run)       # ausente = N/D

    def test_cliente_substituto_sem_usage_continua_compativel(self):
        class SemUso:
            max_requests, used = 100, 0
            def get(self, path, params):
                self.used += 1
                return self_resp(path, params)
        def self_resp(path, params):
            if path == PAGE: return {"instagram_business_account": {"id": USER}}
            if path == USER + "/stories": return {"data": []}
            raise AssertionError(path)
        res, run = self.m.collect(self.m.empty_document(), SemUso(), PAGE, self.zone, 5)
        self.assertNotIn("meta_usage", run)

    def test_retrocompatibilidade_registros_anteriores_sem_meta_usage(self):
        base, run1, _ = self.coletar(None)
        antigo = copy.deepcopy(base)
        for r in antigo["runs"]:
            r.pop("meta_usage", None)                   # arquivo no formato anterior
        self.m.validate_document(antigo, self.zone)
        novo, run2, _ = self.coletar({"X-App-Usage": app(1, 1, 1)}, data=antigo)
        self.assertEqual(novo["runs"][:-1], antigo["runs"])          # historico anterior intacto, sem reescrita
        self.assertNotIn("meta_usage", novo["runs"][0]); self.assertIn("meta_usage", novo["runs"][-1])
        for k, s in antigo["stories"].items():
            self.assertEqual(novo["stories"][k]["snapshots"][:len(s["snapshots"])], s["snapshots"])
        self.m.validate_document(novo, self.zone)

    def test_orcamento_de_requisicoes_inalterado(self):
        sess = Session(lambda u, k: self.resp(u, k, {"X-App-Usage": app()}))
        client = self.m.Client(sess, "PRIVATE_TOKEN", 3)
        res, run = self.m.collect(self.m.empty_document(), client, PAGE, self.zone, 5)
        self.assertLessEqual(len(sess.calls), 3); self.assertEqual(run["request_limit"], 3)
        self.assertEqual(run["meta_usage"]["respostas"], len(sess.calls))      # so conta respostas ja obtidas

    def test_cenarios_de_erro_e_cabecalhos_inesperados_nao_vazam_para_documento_nem_logs(self):
        hostis = [
            {"X-App-Usage": "{\"call_count\": \"EAABsegredo\", \"total_time\": 1e999}", "Authorization": "Bearer PRIVATE_TOKEN"},
            {"X-App-Usage": "https://graph.facebook.com/?access_token=EAAB", "X-Page-Usage": "SECRET_BODY"},
            {"X-Business-Use-Case-Usage": json.dumps({"act_999": [{"type": "PRIVATE_TOKEN EAAB", "call_count": 1}, {"type": "https://x", "call_count": 2}, "SECRET_BODY", 7, None]})},
            {"X-Business-Use-Case-Usage": "{" * 5000, "X-App-Usage": "[" * 5000},
            {"X-App-Usage": "x" * 200000, "Set-Cookie": "SECRET_BODY"},
            {"X-App-Usage": b"\xff\xfe", "X-Page-Usage": 5, "X-Business-Use-Case-Usage": ["act_999"]},
        ]
        for h in hostis:
            self.out.truncate(0); self.out.seek(0)
            _, run, _ = self.coletar(h)
            alvo = json.dumps(run.get("meta_usage", {}), default=str) + self.out.getvalue()
            for sec in SEGREDOS + ("EAABsegredo", "act_999"):
                self.assertNotIn(sec, alvo, sec)

    def test_documento_gravado_nao_contem_informacao_sensivel(self):
        h = {"X-App-Usage": app(), "X-Business-Use-Case-Usage": bus(uso(), conta="act_999"), "Set-Cookie": "SECRET_BODY", "Authorization": "Bearer PRIVATE_TOKEN"}
        res, run, _ = self.coletar(h)
        txt = json.dumps(run["meta_usage"])
        for s in SEGREDOS:
            self.assertNotIn(s, txt)
        self.assertEqual(set(run["meta_usage"]), {"schema", "observado_em", "respostas", "respostas_com_cabecalho", "respostas_ilegiveis", "app", "page", "business_use_case"})


def iter_now():
    from datetime import datetime, timedelta, timezone
    t = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)
    def f():
        nonlocal t
        t += timedelta(seconds=1)
        return t.isoformat()
    return f


class ResumoCatalogo(unittest.TestCase):
    def run_(self, fim, mu):
        return {"finished_at": fim, "meta_usage": mu}

    def mu(self, c, tipo="instagram", obs="2026-12-19T10:00:00+00:00", **kw):
        return {"schema": 1, "observado_em": obs, "respostas": 3, "respostas_com_cabecalho": 3, "respostas_ilegiveis": 0,
                "app": {"respostas": 3, "call_count_max": c, "total_cputime_max": 1, "total_time_max": 0}, "page": None,
                "business_use_case": {"respostas": 3, "tipos": {tipo: {"respostas": 3, "call_count_max": c, "total_cputime_max": 2, "total_time_max": 3, "tempo_recuperacao_max_min": kw.get("r")}}}}

    def test_resumo_usa_maximo_das_ultimas_24h_e_ignora_execucoes_antigas(self):
        d = {"runs": [self.run_("2026-12-17T10:00:00+00:00", self.mu(99)), self.run_("2026-12-19T08:00:00+00:00", self.mu(20)),
                      self.run_("2026-12-19T10:00:00+00:00", self.mu(35, obs="2026-12-19T10:00:00+00:00"))]}
        r = gc.resumo_uso_api(d)
        self.assertEqual((r["execucoes_janela"], r["execucoes_com_medicao"], r["ultima_medicao"]), (2, 2, "2026-12-19T10:00:00+00:00"))
        self.assertEqual(r["categorias"]["app"]["call_count_max"], 35)
        self.assertEqual(r["categorias"]["business_use_case"]["instagram"]["call_count_max"], 35)

    def test_sem_medicao_e_nd_nunca_zero(self):
        d = {"runs": [{"finished_at": "2026-12-19T10:00:00+00:00"}, {"finished_at": "2026-12-19T09:00:00+00:00", "meta_usage": {"respostas_com_cabecalho": 0}}]}
        r = gc.resumo_uso_api(d)
        self.assertEqual((r["execucoes_com_medicao"], r["ultima_medicao"], r["categorias"]), (0, None, {"app": None, "page": None, "business_use_case": None}))
        self.assertIsNone(gc.resumo_uso_api({"runs": []})); self.assertIsNone(gc.resumo_uso_api(None))

    def test_zero_legitimo_permanece_zero(self):
        d = {"runs": [self.run_("2026-12-19T10:00:00+00:00", self.mu(0))]}
        self.assertEqual(gc.resumo_uso_api(d)["categorias"]["app"]["call_count_max"], 0)

    def test_historico_anterior_sem_medicao_fica_nd_sem_inventar_valores(self):
        # fixture estavel: execucoes anteriores ao monitoramento nao possuem medicao
        legado = {"runs": [{"finished_at": "2026-12-19T10:00:00+00:00"}, {"finished_at": "2026-12-19T09:00:00+00:00"}]}
        r = gc.resumo_uso_api(legado)
        self.assertEqual(r["execucoes_com_medicao"], 0)
        self.assertIsNone(r["ultima_medicao"])
        self.assertIsNone(r["maior_percentual"])
        self.assertEqual(r["nivel"], "nd")

    def test_inventario_real_atual_e_compativel(self):
        # arquivo dinamico (muda a cada coleta): valida compatibilidade e consistencia, nao contagens fixas
        real = json.loads((ROOT / "dados" / "stories.json").read_text(encoding="utf-8"))
        r = gc.resumo_uso_api(real)
        self.assertGreaterEqual(r["execucoes_com_medicao"], 0)
        self.assertLessEqual(r["execucoes_com_medicao"], r["execucoes_janela"])
        self.assertLessEqual(r["respostas_com_cabecalho"], r["respostas_total"])
        self.assertIn(r["cobertura"], ("integral", "parcial", "nenhuma"))
        if r["execucoes_com_medicao"] == 0:
            self.assertIsNone(r["ultima_medicao"])
            self.assertIsNone(r["maior_percentual"])   # N/D: nunca inventar valores
        else:
            self.assertIsNotNone(r["ultima_medicao"])
            self.assertIsNotNone(r["maior_percentual"])
            self.assertGreaterEqual(r["maior_percentual"], 0)

    def test_catalogo_gerado_traz_uso_api_so_para_stories(self):
        arquivos = gc.inventariar_arquivos(ROOT, esquemas=())
        self.assertEqual([a["caminho"] for a in arquivos if "uso_api" in a], ["dados/stories.json"])

    # --- PR #45, verificacao final: cobertura, maior percentual e seguranca no catalogo ---
    def test_cobertura_integral_parcial_e_nenhuma(self):
        integral = gc.resumo_uso_api({"runs": [self.run_("2026-12-19T10:00:00+00:00", self.mu(10)), self.run_("2026-12-19T09:00:00+00:00", self.mu(5))]})
        self.assertEqual((integral["cobertura"], integral["respostas_total"], integral["respostas_com_cabecalho"]), ("integral", 6, 6))
        mu = self.mu(10); mu["respostas"], mu["respostas_com_cabecalho"], mu["respostas_ilegiveis"] = 10, 4, 6
        parcial = gc.resumo_uso_api({"runs": [self.run_("2026-12-19T10:00:00+00:00", mu)]})
        self.assertEqual((parcial["cobertura"], parcial["respostas_total"], parcial["respostas_com_cabecalho"]), ("parcial", 10, 4))
        legado = gc.resumo_uso_api({"runs": [self.run_("2026-12-19T10:00:00+00:00", self.mu(10)), {"finished_at": "2026-12-19T09:00:00+00:00"}]})
        self.assertEqual(legado["cobertura"], "parcial")           # execucao sem medicao na janela => nao integral
        sem = {"schema": 1, "respostas": 7, "respostas_com_cabecalho": 0, "respostas_ilegiveis": 7}
        nenhuma = gc.resumo_uso_api({"runs": [self.run_("2026-12-19T10:00:00+00:00", sem)]})
        self.assertEqual((nenhuma["cobertura"], nenhuma["respostas_total"], nenhuma["respostas_com_cabecalho"], nenhuma["nivel"]), ("nenhuma", 7, 0, "nd"))
        self.assertIsNone(nenhuma["maior_percentual"]); self.assertIsNone(nenhuma["ultima_medicao"])

    def test_contagem_inconsistente_nao_inventa_cobertura(self):
        mu = self.mu(10); mu["respostas"], mu["respostas_com_cabecalho"] = 1, 5
        r = gc.resumo_uso_api({"runs": [self.run_("2026-12-19T10:00:00+00:00", mu)]})
        self.assertLessEqual(r["respostas_com_cabecalho"], r["respostas_total"])

    def test_ultima_execucao_registra_o_fim_da_ultima_coleta(self):
        r = gc.resumo_uso_api({"runs": [self.run_("2026-12-19T10:00:00+00:00", self.mu(1)), self.run_("2026-12-19T13:00:00Z", {"respostas": 0})]})
        self.assertEqual(r["ultima_execucao"], "2026-12-19T13:00:00+00:00")
        self.assertEqual(r["ultima_medicao"], "2026-12-19T10:00:00+00:00")   # medicao antiga nao e a da ultima execucao

    def test_nivel_usa_o_maior_percentual_entre_todas_as_dimensoes(self):
        def mu(app_c, page_c, tipo_c, cpu=1, t=1):
            m = self.mu(tipo_c, cpu=0); m["app"] = {"respostas": 3, "call_count_max": app_c, "total_cputime_max": 0, "total_time_max": 0}
            m["page"] = {"respostas": 3, "call_count_max": page_c, "total_cputime_max": 0, "total_time_max": 0}
            tp = m["business_use_case"]["tipos"]["instagram"]; tp.update({"call_count_max": tipo_c, "total_cputime_max": cpu, "total_time_max": t}); return m
        def n(m):
            return gc.resumo_uso_api({"runs": [self.run_("2026-12-19T10:00:00+00:00", m)]})
        self.assertEqual((n(mu(10, 10, 10))["nivel"], n(mu(10, 10, 10))["maior_percentual"]), ("normal", 10))
        self.assertEqual(n(mu(49, 49, 49))["nivel"], "normal"); self.assertEqual(n(mu(50, 0, 0, 0, 0))["nivel"], "atencao")
        self.assertEqual(n(mu(0, 79, 0, 0, 0))["nivel"], "atencao")
        self.assertEqual(n(mu(0, 0, 0, 80, 0))["nivel"], "critico")            # so cpu de um caso de uso
        self.assertEqual(n(mu(0, 0, 0, 0, 95))["maior_percentual"], 95)        # so total_time
        self.assertEqual(n(mu(0, 85, 5))["nivel"], "critico")                  # so a pagina
        self.assertEqual(n(mu(0, 0, 0, 0, 0))["maior_percentual"], 0)          # zero legitimo != N/D

    def test_limites_sao_os_internos_de_50_e_80(self):
        self.assertEqual(gc.limites_uso(), (50, 80))
        cfg = json.loads((ROOT / "historico" / "interface" / "status-config.json").read_text(encoding="utf-8"))["consumo_api"]
        self.assertIn("NAO sao limites oficiais da Meta", cfg["_doc"])

    def test_catalogo_nao_carrega_nada_alem_de_agregados_mesmo_com_cabecalhos_hostis(self):
        hostil = {"respostas": 5, "respostas_com_cabecalho": 5, "respostas_ilegiveis": 0, "observado_em": "2026-12-19T10:00:00+00:00",
                  "app": {"respostas": 5, "call_count_max": 3, "total_cputime_max": 1, "total_time_max": 1, "access_token": "EAABsecreto", "url": "https://graph.facebook.com/x?access_token=EAAB"},
                  "page": None, "token": "PRIVATE_TOKEN", "business_use_case": {"respostas": 5, "tipos": {"act_999": {"call_count_max": 1, "total_cputime_max": 1, "total_time_max": 1, "tempo_recuperacao_max_min": 1, "extra": "SECRET_BODY"},
                  "instagram": {"call_count_max": float("inf"), "total_cputime_max": "EAAB", "total_time_max": True, "tempo_recuperacao_max_min": None}}}}
        r = gc.resumo_uso_api({"runs": [self.run_("2026-12-19T10:00:00+00:00", hostil)], "access_token": "PRIVATE_TOKEN"})
        # so valores numericos e rotulos de categoria; nenhum campo desconhecido ou valor textual livre
        texto = json.dumps(r)
        for s in ("EAAB", "PRIVATE_TOKEN", "SECRET_BODY", "https://", "access_token", "token"):
            self.assertNotIn(s, texto, s)
        self.assertEqual(set(r), {"janela_horas", "execucoes_janela", "execucoes_com_medicao", "ultima_medicao", "ultima_execucao", "respostas_total",
                                  "respostas_com_cabecalho", "cobertura", "maior_percentual", "nivel", "categorias"})

    def test_entradas_inesperadas_nunca_levantam(self):
        for d in (None, [], "x", {"runs": "x"}, {"runs": [None, 5, "x", {"finished_at": 7}]}, {"runs": [{"finished_at": "lixo"}]},
                  {"runs": [{"finished_at": "2026-12-19T10:00:00Z", "meta_usage": "x"}]},
                  {"runs": [{"finished_at": "2026-12-19T10:00:00Z", "meta_usage": {"respostas": "9", "respostas_com_cabecalho": [1], "app": 3}}]}):
            gc.resumo_uso_api(d)


if __name__ == "__main__":
    unittest.main()
