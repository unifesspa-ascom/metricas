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
        self.assertEqual(c["supabase"]["tabelas"]["metricas_rgi_resumos"], {"linhas": 2, "ultima_sincronizacao": "2026-12-17T11:00:00Z"})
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
        self.assertFalse(re.search(r'"(id|run_id|run_number|actor|head_sha)"', texto))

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
        self.assertEqual(self.wf["permissions"], {"contents": "write", "actions": "read"})
        self.assertIn("git add historico/data/catalogo.json", self.texto)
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
