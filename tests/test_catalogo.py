"""E6: gerador do catálogo (scripts/gerar_catalogo.py). Offline: GitHub e Supabase são simulados."""
import datetime as dt
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import gerar_catalogo as g  # noqa: E402

CFG = g.carregar_config()
AGORA = dt.datetime(2026, 12, 18, 16, 0, tzinfo=dt.timezone.utc)


def run(conclusao, hora, status="completed", evento="schedule"):
    return {"status": status, "conclusion": conclusao, "event": evento, "created_at": hora, "updated_at": hora}


class Catalogo(unittest.TestCase):
    def test_catalogo_corresponde_ao_diretorio_real(self):
        arquivos = g.inventariar_arquivos(ROOT)
        reais = {f"{d}/{p.name}" for d in g.DIRETORIOS for p in (ROOT / d).glob("*.json") if p.name != "catalogo.json"}
        self.assertEqual({a["caminho"] for a in arquivos}, reais)
        self.assertTrue(all(a["json_valido"] for a in arquivos))

    def test_catalogo_versionado_so_lista_arquivos_que_existem(self):
        # Só a direção "listado => existe" é verificada: novos arquivos de coleta podem chegar minutos antes do catálogo
        # ser regerado, e isso não pode derrubar a CI nem o próprio workflow do catálogo.
        publicado = json.loads((ROOT / "historico/data/catalogo.json").read_text(encoding="utf-8"))
        self.assertEqual(publicado["schema_version"], 1)
        self.assertTrue(publicado["arquivos"])
        for a in publicado["arquivos"]:
            self.assertTrue((ROOT / a["caminho"]).exists(), a["caminho"])

    def test_datas_respeitam_a_precisao_disponivel(self):
        self.assertEqual(g.normalizar_data("2026-12-18"), ("2026-12-18", "dia"))
        self.assertEqual(g.normalizar_data("2026-12-18T09:34:57+00:00"), ("2026-12-18T09:34:57Z", "hora"))
        self.assertEqual(g.normalizar_data("2026-12-17T15:41:27-03:00"), ("2026-12-17T18:41:27Z", "hora"))
        self.assertEqual(g.normalizar_data("lixo"), (None, None))
        self.assertEqual(g.normalizar_data(None), (None, None))

    def test_metadados_por_fonte_nao_dependem_de_commits(self):
        por_nome = {a["caminho"]: a for a in g.inventariar_arquivos(ROOT)}
        self.assertEqual(por_nome["dados/stories.json"]["campo_data"], "runs[-1].finished_at")
        self.assertEqual(por_nome["dados/stories.json"]["precisao"], "hora")
        self.assertEqual(por_nome["dados/contas.json"]["campo_data"], "observations[-1].captured_at")
        self.assertEqual(por_nome["historico/data/metricool-audience.json"]["campo_data"], "collectedOn")
        self.assertIn("status", por_nome["dados/stories.json"]["coleta"])
        self.assertGreater(por_nome["dados/stories.json"]["registros"], 0)
        self.assertEqual(por_nome["historico/data/metricool-collabs-2026-q1.json"]["registros"], 0)  # vazio legítimo preservado
        self.assertEqual(por_nome["historico/data/metricool-strategy-2026-q4.json"]["periodo"], {"tipo": "trimestre", "ano": 2026, "trimestre": 4})
        self.assertEqual(por_nome["historico/data/metricool-demographics-2026-12.json"]["periodo"], {"tipo": "mes", "ano": 2026, "mes": 12})

    def test_arquivo_invalido_e_marcado_sem_derrubar_o_catalogo(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            (raiz / "historico/data").mkdir(parents=True); (raiz / "dados").mkdir()
            (raiz / "historico/data/quebrado.json").write_text("{nao e json", encoding="utf-8")
            (raiz / "historico/data/ok.json").write_text('{"records": []}', encoding="utf-8")
            a = {x["nome"]: x for x in g.inventariar_arquivos(raiz)}
            self.assertFalse(a["quebrado.json"]["json_valido"])
            self.assertEqual(a["ok.json"]["registros"], 0)

    def test_ausencias_esperadas_sao_listadas_sem_serem_falha(self):
        ausentes = g.ausentes_esperados(g.inventariar_arquivos(ROOT), dt.datetime(2026, 12, 18, tzinfo=g.BRT))
        self.assertIn("metricool-demographics-2026-10.json", ausentes)
        self.assertIn("metricool-demographics-2026-11.json", ausentes)
        self.assertNotIn("metricool-demographics-2026-12.json", ausentes)   # existe
        self.assertNotIn("metricool-strategy-2026-q4.json", ausentes)

    def test_execucoes_cancelada_nao_e_falha_e_sucesso_posterior_resolve(self):
        runs = [run("cancelled", "2026-12-18T12:00:00Z"), run("success", "2026-12-18T09:00:00Z"), run("failure", "2026-12-17T09:00:00Z")]
        r = g.resumir_execucoes(runs)
        self.assertEqual(r["ultima"]["conclusao"], "cancelled")
        self.assertEqual(r["ultima_conclusiva"]["conclusao"], "success")   # cancelada ignorada; sucesso posterior à falha
        self.assertEqual(r["ultimo_sucesso"]["concluida_em"], "2026-12-18T09:00:00Z")
        r2 = g.resumir_execucoes([run("failure", "2026-12-18T09:00:00Z"), run("success", "2026-12-17T09:00:00Z")])
        self.assertEqual(r2["ultima_conclusiva"]["conclusao"], "failure")
        self.assertEqual(g.resumir_execucoes([run(None, "x", status="in_progress")])["ultima"], None)

    def _montar(self, gh, sb, anterior=None):
        return g.montar(CFG, hoje=AGORA, anterior=anterior, repo="o/r", token="t", supabase=("https://x.supabase.co", "chave-teste"), buscar_gh=gh, buscar_sb=sb)

    def test_montagem_com_evidencias_simuladas(self):
        def gh(url, cab):
            return {"state": "active"} if "/runs" not in url else {"workflow_runs": [run("success", "2026-12-18T09:00:00Z")]}
        def sb(url, cab):
            return [{"sincronizado_em": "2026-12-17T11:00:00+00:00"}, {"sincronizado_em": "2026-12-16T11:00:00+00:00"}]
        c = self._montar(gh, sb)
        self.assertTrue(c["execucoes"]["disponivel"]); self.assertTrue(c["supabase"]["disponivel"])
        t = c["supabase"]["tabelas"]["metricas_rgi_resumos"]
        self.assertEqual({k: t[k] for k in ("linhas", "ultima_sincronizacao")}, {"linhas": 2, "ultima_sincronizacao": "2026-12-17T11:00:00Z"})
        self.assertIn("update-stories.yml", c["execucoes"]["workflows"])

    def test_falha_de_evidencia_preserva_a_anterior_sem_inventar(self):
        anterior = {"execucoes": {"obtido_em": "2026-12-17T00:00:00Z", "workflows": {"update-stories.yml": {"estado": "active"}}},
                    "supabase": {"obtido_em": "2026-12-17T00:00:00Z", "tabelas": {"metricas_rgi_resumos": {"linhas": 3, "ultima_sincronizacao": "2026-12-17T11:46:02Z"}}}}
        def quebra(url, cab):
            raise OSError("rede fora")
        c = self._montar(quebra, quebra, anterior)
        self.assertFalse(c["execucoes"]["disponivel"]); self.assertEqual(c["execucoes"]["motivo"], "api_indisponivel")
        self.assertEqual(c["execucoes"]["workflows"], anterior["execucoes"]["workflows"])
        self.assertFalse(c["supabase"]["disponivel"])
        self.assertEqual(c["supabase"]["tabelas"], anterior["supabase"]["tabelas"])
        self.assertEqual(c["supabase"]["obtido_em"], "2026-12-17T00:00:00Z")   # carimbo antigo, não renovado

    def test_sem_credencial_nao_derruba_o_catalogo(self):
        c = g.montar(CFG, hoje=AGORA, repo=None, token=None, supabase=(None, None))
        self.assertEqual(c["execucoes"]["motivo"], "sem_credencial_de_leitura")
        self.assertEqual(c["supabase"]["motivo"], "configuracao_ausente")
        self.assertTrue(c["arquivos"])

    def test_nao_ha_commit_quando_so_o_carimbo_de_geracao_muda(self):
        gh = lambda url, cab: {"state": "active"} if "/runs" not in url else {"workflow_runs": []}
        sb = lambda url, cab: []
        with tempfile.TemporaryDirectory() as t:
            destino = Path(t) / "catalogo.json"
            a = self._montar(gh, sb)
            self.assertTrue(g.escrever(a, destino))
            antes = destino.read_text(encoding="utf-8")
            outro = json.loads(json.dumps(a)); outro["gerado_em"] = "2026-12-19T00:00:00Z"
            outro["execucoes"]["obtido_em"] = "2026-12-19T00:00:00Z"; outro["supabase"]["obtido_em"] = "2026-12-19T00:00:00Z"
            self.assertFalse(g.escrever(outro, destino))            # só carimbos mudaram: arquivo intacto
            self.assertEqual(destino.read_text(encoding="utf-8"), antes)
            outro["supabase"]["tabelas"]["metricas_rgi_resumos"]["linhas"] = 9
            self.assertTrue(g.escrever(outro, destino))             # mudança real: grava

    def test_catalogo_nao_expoe_segredos_logs_ou_urls(self):
        texto = (ROOT / "historico/data/catalogo.json").read_text(encoding="utf-8")
        chave = g.ler_config_supabase()[1]
        self.assertTrue(chave and chave not in texto)
        for proibido in ("https://", "http://", "apikey", "Bearer", "ghp_", "github_pat", "secret", "token", "/logs", "html_url"):
            self.assertNotIn(proibido, texto, proibido)
        self.assertFalse(re.search(r'"(run_id|run_number|actor|head_sha)"', texto))
        cat = json.loads(texto)   # "id" só pode existir como identificador de linha da matriz de cobertura
        self.assertNotIn('"id"', json.dumps({k: v for k, v in cat.items() if k != "cobertura"}))

    def test_configuracao_central_e_consistente(self):
        self.assertEqual(CFG["limites"]["diaria"], {"rotulo": "diária", "atualizada_horas": 36, "atencao_horas": 72})
        self.assertEqual(CFG["limites"]["3h"], {"rotulo": "a cada 3 horas", "atualizada_horas": 6, "atencao_horas": 12})
        ids = [f["id"] for f in CFG["fontes"]]
        self.assertEqual(len(ids), len(set(ids)))
        for f in CFG["fontes"]:
            self.assertIn(f["categoria"], {"operacional", "historica", "legada", "desativada"})
            for k in ("nome", "identificacao", "origem", "coleta", "armazenamento", "atualizacao", "frequencia_texto", "explicacao", "evidencia"):
                self.assertTrue(f.get(k), f["id"] + " " + k)
            if f["categoria"] == "operacional":
                self.assertIn(f["frequencia"], CFG["limites"]); self.assertTrue(f["acao"], f["id"])
            for w in ([f["evidencia"].get("workflow")] if f["evidencia"].get("workflow") else []) + f["evidencia"].get("workflows", []):
                self.assertTrue((ROOT / ".github/workflows" / w).exists(), w)
            if f["evidencia"].get("arquivo"):
                self.assertTrue((ROOT / f["evidencia"]["arquivo"]).exists(), f["evidencia"]["arquivo"])
        texto = json.dumps(CFG, ensure_ascii=False)
        self.assertNotIn("ChatGPT", texto)   # sem identificadores privados da automação externa


class WorkflowCatalogo(unittest.TestCase):
    def setUp(self):
        import yaml
        self.wf = yaml.safe_load((ROOT / ".github/workflows/catalogo.yml").read_text(encoding="utf-8"))
        self.texto = (ROOT / ".github/workflows/catalogo.yml").read_text(encoding="utf-8")

    def test_gatilhos_nao_formam_ciclo(self):
        on = self.wf.get("on", self.wf.get(True))
        self.assertIn("!historico/data/catalogo.json", on["push"]["paths"])
        self.assertNotIn("catalogo", " ".join(on["workflow_run"]["workflows"]).lower())
        self.assertEqual(self.wf["concurrency"]["cancel-in-progress"], False)
        self.assertIn("schedule", on); self.assertIn("workflow_dispatch", on)

    def test_permissoes_minimas_e_escopo_de_commit(self):
        # Permissoes por job (PR de reducao de permissoes): so o publicador escreve; ver test_workflow_permissoes.py.
        self.assertEqual(self.wf["permissions"], {})
        self.assertEqual(self.wf["jobs"]["gerar"]["permissions"], {"contents": "read", "actions": "read"})
        self.assertEqual(self.wf["jobs"]["publicar"]["permissions"], {"contents": "write"})
        self.assertIn("catalogo_artefato.py publicar", self.texto)   # o commit so toca ALVO (git add ALVO + verificacao do indice)
        self.assertNotIn("git add .", self.texto); self.assertNotIn("git add -A", self.texto)
        self.assertNotIn("secrets.", self.texto)          # nenhum segredo (usa só o token da execução)
        self.assertIn("github.ref == 'refs/heads/main'", self.texto)

    def test_workflows_monitorados_existem_e_nao_foram_alterados_por_esta_etapa(self):
        on = self.wf.get("on", self.wf.get(True))
        nomes = {}
        for p in (ROOT / ".github/workflows").glob("*.yml"):
            import yaml
            nomes[yaml.safe_load(p.read_text(encoding="utf-8"))["name"]] = p.name
        for n in on["workflow_run"]["workflows"]:
            self.assertIn(n, nomes, n)


if __name__ == "__main__":
    unittest.main()


# ---------- Ajustes da revisão do PR #41 ----------
import verificar_publicacao as vp  # noqa: E402

ESQ = CFG["esquemas"]
POSTS_OK = {"atualizado": "2026-12-18", "facebook": [], "instagram": []}


class Integridade(unittest.TestCase):
    def test_estrutura_valida_inclusive_resultado_vazio(self):
        r = g.validar_estrutura("dados/posts.json", POSTS_OK, ESQ, "2026-12-18")
        self.assertEqual(r, {"valida": True, "problemas": []})   # listas vazias são legítimas

    def test_chave_ausente_tipo_incompativel_e_data_ausente(self):
        r = g.validar_estrutura("dados/posts.json", {"atualizado": "x", "facebook": {}}, ESQ, None)
        self.assertFalse(r["valida"])
        for cod in ("chave_ausente:instagram", "tipo_incompativel:facebook", "data_de_coleta_ausente_ou_invalida"):
            self.assertIn(cod, r["problemas"])

    def test_raiz_que_nao_e_objeto_e_arquivo_sem_esquema(self):
        self.assertEqual(g.validar_estrutura("dados/posts.json", [], ESQ, "2026-12-18")["problemas"], ["raiz_nao_e_objeto"])
        self.assertIsNone(g.validar_estrutura("dados/desconhecido.json", {}, ESQ))

    def test_fonte_e_periodo_incompativeis_com_o_nome(self):
        dados = {"source": "Outra", "start": "2026-01-01", "end": "2026-01-31", "records": []}
        r = g.validar_estrutura("historico/data/metricool-collabs-2026-q4.json", dados, ESQ, "2026-12-18")
        self.assertIn("fonte_incompativel", r["problemas"])
        self.assertIn("periodo_incompativel_com_o_nome", r["problemas"])

    def test_json_invalido_no_inventario(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "dados").mkdir(); (Path(d) / "historico/data").mkdir(parents=True)
            (Path(d) / "dados/posts.json").write_text("{quebrado", encoding="utf-8")
            (Path(d) / "dados/ok.json").write_text(json.dumps(POSTS_OK), encoding="utf-8")
            itens = {a["nome"]: a for a in g.inventariar_arquivos(d, esquemas=ESQ)}
        self.assertFalse(itens["posts.json"]["json_valido"])
        self.assertTrue(itens["ok.json"]["json_valido"])

    def test_catalogo_real_sem_problemas_estruturais(self):
        cat = json.loads((ROOT / "historico/data/catalogo.json").read_text(encoding="utf-8"))
        com_esquema = [a for a in cat["arquivos"] if a.get("estrutura")]
        self.assertGreaterEqual(len(com_esquema), 10)
        self.assertEqual([a["caminho"] for a in com_esquema if not a["estrutura"]["valida"]], [])


class Cadencia(unittest.TestCase):
    def test_cadencia_e_ocorrencias_so_com_evidencia_real(self):
        base = AGORA - dt.timedelta(hours=30)
        iso = lambda h: (base + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
        runs = [run("success", iso(0)), run("success", iso(10)), run("failure", iso(12)), run("cancelled", iso(20), evento="workflow_dispatch"),
                run("success", iso(29)), run(None, iso(29.5), status="in_progress")]
        cad, oc = g.cadencia_e_ocorrencias(runs, AGORA)
        self.assertEqual((cad["execucoes"], cad["agendadas"]), (5, 4))
        self.assertEqual(cad["intervalo_maximo_horas"], 17.0)
        self.assertEqual([o["conclusao"] for o in oc].count("failure"), 1)
        self.assertEqual({o["conclusao"] for o in oc}, {"failure", "cancelled"})
        self.assertEqual(g.cadencia_e_ocorrencias([], AGORA)[1], [])

    def test_execucoes_antigas_ficam_fora_da_janela(self):
        antigo = (AGORA - dt.timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
        cad, oc = g.cadencia_e_ocorrencias([run("failure", antigo)], AGORA)
        self.assertEqual((cad["execucoes"], oc), (0, []))


class Cobertura(unittest.TestCase):
    def test_periodos_desde_2025_ate_o_atual(self):
        p = g.periodos_desde("2025-Q1", dt.date(2026, 12, 18))
        self.assertEqual((p[0], p[-1], len(p)), ("2025-Q1", "2026-Q4", 8))

    def test_supabase_devolve_periodos(self):
        linhas = [{"ano": 2026, "trimestre": 4, "sincronizado_em": "2026-12-17T11:00:00Z"}, {"ano": 2025, "trimestre": 1, "sincronizado_em": "2026-12-16T11:00:00Z"}]
        saida, erro = g.coletar_supabase({"t": "ano,trimestre,sincronizado_em"}, "https://x", "k", buscar=lambda u, c: linhas)
        self.assertIsNone(erro)
        self.assertEqual(saida["t"]["periodos"], ["2025-Q1", "2026-Q4"])
        self.assertEqual(saida["t"]["ultima_sincronizacao"], "2026-12-17T11:00:00Z")

    def test_cobertura_real_nao_inventa_celulas(self):
        cat = json.loads((ROOT / "historico/data/catalogo.json").read_text(encoding="utf-8"))
        cob = cat["cobertura"]
        self.assertEqual(cob["desde"], "2025-Q1")
        arquivos = {a["caminho"] for a in cat["arquivos"]}
        for linha in cob["linhas"]:
            for per, cel in linha["celulas"].items():
                self.assertTrue(per >= "2025-Q1")
                self.assertIn(cel["estado"], ("coberto", "vazio", "sem-arquivo"))
                if cel["estado"] != "sem-arquivo" and linha.get("arquivo"):
                    self.assertIn(linha["arquivo"], arquivos)


class PublicacaoNoAmbientePublicado(unittest.TestCase):
    def test_site_acompanha_quando_serve_o_gerado_em_esperado(self):
        respostas = iter([{"gerado_em": "2026-12-18T10:00:00Z"}, {"gerado_em": "2026-12-18T10:00:00Z"}, {"gerado_em": "2026-12-18T13:00:00Z"}])
        esperas = []
        ok, motivo, visto = vp.verificar("u", "2026-12-18T13:00:00Z", buscar=lambda u: next(respostas), tentativas=5, espera=7, dormir=esperas.append)
        self.assertEqual((ok, motivo, visto), (True, "publicado", "2026-12-18T13:00:00Z"))
        self.assertEqual(esperas, [7, 7])

    def test_site_desatualizado_gera_aviso_sem_falhar(self):
        ok, motivo, visto = vp.verificar("u", "2026-12-18T13:00:00Z", buscar=lambda u: {"gerado_em": "2026-12-15T00:00:00Z"}, tentativas=3, espera=0, dormir=lambda s: None)
        self.assertEqual((ok, motivo), (False, "versao_anterior"))

    def test_site_fora_do_ar(self):
        def cai(u):
            raise OSError("fora")
        ok, motivo, _ = vp.verificar("u", "x", buscar=cai, tentativas=2, espera=0, dormir=lambda s: None)
        self.assertEqual((ok, motivo), (False, "site_indisponivel"))

    def test_url_publica_usa_github_pages_do_repositorio(self):
        self.assertEqual(vp.url_publica("unifesspa-ascom/metricas"), "https://unifesspa-ascom.github.io/metricas/historico/data/catalogo.json")

    def test_workflow_publica_com_token_padrao_e_confere_o_pages(self):
        txt = (ROOT / ".github/workflows/catalogo.yml").read_text(encoding="utf-8")
        self.assertIn("github.token", txt)                   # token efêmero da execução
        self.assertNotIn("secrets.", txt)                    # sem tokens pessoais nem credenciais administrativas
        self.assertNotRegex(txt, r"\bPAT\b")
        self.assertIn("scripts/verificar_publicacao.py", txt)
        self.assertIn("resultado == 'publicado'", txt)
        self.assertIn("continue-on-error: true", txt)
        self.assertIn("refs/heads/main", txt)
        self.assertIn("!historico/data/catalogo.json", txt)   # evita ciclo de commits


class CoberturaContas(unittest.TestCase):
    """Completude da última observação de conta: a atualidade do arquivo não prova Insights coletados."""
    OBS = {"date": "2026-12-20", "networks": {"facebook": {"followers_count": 1, "insights": {}}, "instagram": {"followers_count": 2, "insights": {}}}}

    def test_itens_esperados_espelham_o_coletor(self):
        import account_observations as ao
        self.assertEqual(g.CONTAS_ESPERADAS["facebook"], ao.FB_METRICS)
        self.assertEqual(g.CONTAS_ESPERADAS["instagram"], ao.IG_METRICS)

    def test_observacao_anterior_so_com_seguidores_nao_e_completa(self):
        c = g.relatorio_coleta("dados/contas.json", {"observations": [self.OBS]})
        self.assertEqual(c["status"], "no_data_available")
        self.assertEqual(c["origem"], "derivada")
        self.assertEqual((c["redes"]["facebook"]["observados"], c["redes"]["facebook"]["esperados"]), (1, 7))
        self.assertEqual(list(c["redes"]["instagram"]["problemas"]), ["sem_registro"])

    def test_cobertura_registrada_e_motivos_por_metrica(self):
        obs = {"date": "2026-12-21", "collection": {"status": "partial"}, "networks": {
            "facebook": {"followers_count": 1, "insights": {"page_media_view": {"value": 0, "end_time": "2026-12-21T08:00:00+00:00"}},
                         "coverage": {"page_views_total": {"status": "insufficient_permission", "reason": "meta_10"},
                                      "page_post_engagements": {"status": "no_data_available", "reason": "empty_data"}}},
            "instagram": {"followers_count": 2, "insights": {m: {"value": 0} for m in g.CONTAS_ESPERADAS["instagram"]}}}}
        c = g.relatorio_coleta("dados/contas.json", {"observations": [self.OBS, obs]})
        self.assertEqual((c["status"], c["origem"], c["data"]), ("partial", "registrada", "2026-12-21"))
        fb = c["redes"]["facebook"]
        self.assertEqual(fb["status"], "partial")
        self.assertEqual(fb["problemas"]["insufficient_permission"], ["page_views_total"])
        self.assertEqual(fb["problemas"]["no_data_available"], ["page_post_engagements"])
        self.assertEqual(fb["problemas"]["sem_registro"][0], "page_daily_follows_unique")   # sem motivo gravado
        self.assertEqual(c["redes"]["instagram"]["status"], "complete")      # zeros legítimos contam como coletados
        self.assertNotIn("reason", json.dumps(c))                            # motivos livres não vão para o catálogo

    def test_coleta_completa_e_ausencia_de_observacoes(self):
        ins = {"facebook": {"followers_count": 1, "insights": {m: {"value": 1, "end_time": "2026-12-20T08:00:00+00:00"} for m in g.CONTAS_ESPERADAS["facebook"]}},
               "instagram": {"followers_count": 1, "insights": {m: {"value": 1} for m in g.CONTAS_ESPERADAS["instagram"]}}}
        self.assertEqual(g.relatorio_coleta("dados/contas.json", {"observations": [{"date": "2026-12-20", "networks": ins}]})["status"], "complete")
        self.assertIsNone(g.relatorio_coleta("dados/contas.json", {"observations": []}))
        self.assertIsNone(g.relatorio_coleta("dados/outro.json", {"observations": [self.OBS]}))


class CoberturaContasConteudo(unittest.TestCase):
    """A classificação vem do CONTEÚDO gravado e é coerente com a cobertura e o resumo do coletor."""
    DIA = "2026-12-21"
    FIM = "2026-12-21T08:00:00+00:00"

    def obs(self, fb_ins=None, ig_ins=None, fb_cov=None, ig_cov=None, fb_followers=1, ig_followers=2, collection=None, fb_extra=None, ig_extra=None):
        fb = {"insights": fb_ins if fb_ins is not None else {m: {"value": 0, "end_time": self.FIM} for m in g.CONTAS_ESPERADAS["facebook"]}}
        ig = {"insights": ig_ins if ig_ins is not None else {m: {"value": 0} for m in g.CONTAS_ESPERADAS["instagram"]}}
        if fb_followers is not None: fb["followers_count"] = fb_followers
        if ig_followers is not None: ig["followers_count"] = ig_followers
        if fb_cov is not None: fb["coverage"] = fb_cov
        if ig_cov is not None: ig["coverage"] = ig_cov
        o = {"date": self.DIA, "networks": {"facebook": {**fb, **(fb_extra or {})}, "instagram": {**ig, **(ig_extra or {})}}}
        if collection: o["collection"] = {"status": collection}
        return {"observations": [o]}

    def cob(self, **kw): return g.relatorio_coleta("dados/contas.json", self.obs(**kw))

    def test_zero_legitimo_e_valor(self):
        c = self.cob()                                       # todos os Insights = 0
        self.assertEqual(c["status"], "complete")
        self.assertNotIn("inconsistencias", c)

    def test_null_vazio_e_estruturas_invalidas_nao_sao_valores(self):
        fb = {m: {"value": 0, "end_time": self.FIM} for m in g.CONTAS_ESPERADAS["facebook"]}
        casos = {
            "null": {"value": None, "end_time": self.FIM}, "item_null": None, "vazio": {}, "texto": "7",
            "booleano": {"value": True, "end_time": self.FIM}, "negativo": {"value": -1, "end_time": self.FIM},
            "decimal": {"value": 1.5, "end_time": self.FIM}, "texto_no_valor": {"value": "1", "end_time": self.FIM},
            "sem_end_time": {"value": 1}, "end_time_invalido": {"value": 1, "end_time": "ontem"}, "chave_extra": {"value": 1, "end_time": self.FIM, "x": 1},
        }
        for nome, item in casos.items():
            ins = {**fb, "page_media_view": item}
            c = self.cob(fb_ins=ins)
            self.assertNotEqual(c["status"], "complete", nome)
            self.assertEqual(c["redes"]["facebook"]["observados"], 6, nome)
            self.assertIn("page_media_view", sum(c["redes"]["facebook"]["problemas"].values(), []), nome)
        c = self.cob(fb_ins={**fb, "page_media_view": {"value": None, "end_time": self.FIM}})
        self.assertEqual(c["redes"]["facebook"]["problemas"], {"sem_registro": ["page_media_view"]})   # null = ausente, sem motivo registrado
        c = self.cob(fb_ins={**fb, "page_media_view": {"value": True, "end_time": self.FIM}})
        self.assertEqual(c["redes"]["facebook"]["problemas"], {"validation_error": ["page_media_view"]})

    def test_instagram_valores_invalidos(self):
        for item in ({"value": None}, {}, {"value": False}, {"value": -3}, {"value": 2.0}, {"value": "2"}, {"v": 2}, 5, None):
            ig = {m: {"value": 0} for m in g.CONTAS_ESPERADAS["instagram"]}; ig["reach"] = item
            c = self.cob(ig_ins=ig)
            self.assertEqual(c["redes"]["instagram"]["observados"], 5, item)
            self.assertNotEqual(c["status"], "complete", item)
        self.assertEqual(self.cob(ig_followers=None)["redes"]["instagram"]["problemas"], {"sem_registro": ["followers_count"]})
        for f in (True, -1, "9", 1.0): self.assertEqual(self.cob(ig_followers=f)["redes"]["instagram"]["observados"], 5, f)

    def test_bucket_anterior_nao_conta_como_medicao_atual(self):
        fb = {m: {"value": 3, "end_time": "2026-12-20T08:00:00+00:00"} for m in g.CONTAS_ESPERADAS["facebook"]}   # um dia antes
        cov = {k: {"status": "ok"} for k in ("followers_count", *g.CONTAS_ESPERADAS["facebook"])}
        c = self.cob(fb_ins=fb, fb_cov=cov)
        self.assertNotEqual(c["status"], "complete")
        self.assertEqual(c["redes"]["facebook"]["observados"], 1)
        self.assertEqual(len(c["inconsistencias"]), 6)

    def test_coerencia_com_a_cobertura_e_o_resumo_do_coletor(self):
        fb_cov = {k: {"status": "ok"} for k in ("followers_count", *g.CONTAS_ESPERADAS["facebook"])}
        ig_cov = {k: {"status": "ok"} for k in ("followers_count", *g.CONTAS_ESPERADAS["instagram"])}
        self.assertEqual(self.cob(fb_cov=fb_cov, ig_cov=ig_cov, collection="complete")["status"], "complete")
        # cobertura diz ok, mas o valor é null: inconsistente, nunca complete
        ins = {m: {"value": 0, "end_time": self.FIM} for m in g.CONTAS_ESPERADAS["facebook"]}; ins["page_views_total"] = {"value": None, "end_time": self.FIM}
        c = self.cob(fb_ins=ins, fb_cov=fb_cov, ig_cov=ig_cov, collection="complete")
        self.assertEqual(c["status"], "partial"); self.assertIn("facebook:page_views_total", c["inconsistencias"])
        # cobertura registra problema, mas há valor válido gravado: inconsistente
        cov = {**fb_cov, "page_media_view": {"status": "no_data_available", "reason": "empty_data"}}
        c = self.cob(fb_cov=cov, ig_cov=ig_cov, collection="partial")
        self.assertIn("facebook:page_media_view", c["inconsistencias"]); self.assertNotEqual(c["status"], "complete")
        # resumo gravado diverge do conteúdo
        c = self.cob(fb_cov=fb_cov, ig_cov=ig_cov, collection="partial")
        self.assertEqual(c["status"], "partial"); self.assertIn("collection", c["inconsistencias"])
        c = self.cob(fb_ins={}, fb_followers=None, fb_cov={**{k: {"status": "no_data_available", "reason": "empty_data"} for k in fb_cov}}, ig_cov=ig_cov, collection="complete")
        self.assertIn("collection", c["inconsistencias"]); self.assertEqual(c["redes"]["facebook"]["problemas"], {"no_data_available": ["followers_count", *g.CONTAS_ESPERADAS["facebook"]]})

    def test_motivos_gravados_sao_preservados_mesmo_sem_nenhum_valor_na_rede(self):
        # Rede inteira recusada: o registro só tem cobertura; o catálogo mostra o motivo, não "sem_registro".
        ig_cov = {k: {"status": "insufficient_permission", "reason": "meta_10"} for k in ("followers_count", *g.CONTAS_ESPERADAS["instagram"], "follows_and_unfollows")}
        ig_cov["network"] = {"status": "insufficient_permission", "reason": "all_items"}
        c = self.cob(ig_ins={}, ig_followers=None, ig_cov=ig_cov)
        ig = c["redes"]["instagram"]
        self.assertEqual(ig["status"], "no_data_available")
        self.assertEqual(list(ig["problemas"]), ["insufficient_permission"])
        self.assertEqual(ig["diagnostico"], "insufficient_permission")
        self.assertEqual(c["status"], "partial")
        # conta não vinculada e consulta não executada são estados distintos
        cov = {k: {"status": "not_executed", "reason": "account_id_unavailable"} for k in ("followers_count", *g.CONTAS_ESPERADAS["instagram"])}
        cov["network"] = {"status": "account_unavailable", "reason": "no_instagram_account"}
        ig = self.cob(ig_ins={}, ig_followers=None, ig_cov=cov)["redes"]["instagram"]
        self.assertEqual((list(ig["problemas"]), ig["diagnostico"]), (["not_executed"], "account_unavailable"))

    def test_catalogo_so_leva_codigos_e_nomes_de_metricas(self):
        cov = {"followers_count": {"status": "ok"}, "reach": {"status": "request_error", "reason": "https://x?token=SEGREDO"}}
        txt = json.dumps(g.relatorio_coleta("dados/contas.json", self.obs(ig_cov=cov, ig_ins={})), ensure_ascii=False)
        for proibido in ("SEGREDO", "https", "reason"): self.assertNotIn(proibido, txt)
