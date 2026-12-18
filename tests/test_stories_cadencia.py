"""Proposta de cadencia horaria dos stories: avaliador (somente leitura), conciliacao Meta x Metricool e protecoes."""
import copy
import datetime as dt
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import avaliar_cadencia_stories as av  # noqa: E402
import stories_snapshot as ss  # noqa: E402

T0 = dt.datetime(2026, 12, 20, 0, 0, tzinfo=dt.timezone.utc)
iso = lambda h: (T0 + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(h, conclusao="success", evento="schedule", status="completed"):
    return {"created_at": iso(h), "run_started_at": iso(h), "event": evento, "status": status, "conclusion": conclusao}


class Workflow(unittest.TestCase):
    TXT = (ROOT / ".github/workflows/update-stories.yml").read_text(encoding="utf-8")

    def test_cron_horario_fora_do_inicio_da_hora(self):
        crons = re.findall(r"cron:\s*'([^']+)'", self.TXT)
        self.assertEqual(crons, ["17 * * * *"])
        minuto = crons[0].split()[0]
        self.assertTrue(minuto.isdigit() and 1 <= int(minuto) <= 59)   # nunca :00

    def test_protecoes_da_coleta_preservadas(self):
        for trecho in ("cancel-in-progress: false", "group: instagram-stories-${{ github.repository }}", "timeout-minutes: 15",
                       "REQUEST_BUDGET: '100'", "PAGE_BUDGET: '5'", "permissions: {}", "sem force push",
                       "require(len(after['runs']) == len(before['runs']) + 1)", "require(after['runs'][:-1] == before['runs'])",
                       "require(len(added) <= 1", "git('push', 'origin', 'HEAD:refs/heads/' + branch)",
                       "stories-nao-publicados"):
            self.assertIn(trecho, self.TXT, trecho)
        self.assertNotIn("--force", self.TXT)
        self.assertNotIn("push -f", self.TXT)

    def test_unico_workflow_alterado_na_proposta_de_coleta(self):
        cat = (ROOT / ".github/workflows/catalogo.yml").read_text(encoding="utf-8")
        bloco = cat.split("workflow_run:")[1].split("types:")[0]
        self.assertNotIn("Observar stories do Instagram", bloco)   # evita dobrar commits/builds a cada coleta horaria
        for nome in ("Atualizar Metricas", "Observacoes de conta Meta", "Auditoria cruzada das redes"):
            self.assertIn(nome, bloco)

    def test_painel_continua_com_limites_6_e_12_horas(self):
        cfg = json.loads((ROOT / "historico/interface/status-config.json").read_text(encoding="utf-8"))
        self.assertEqual((cfg["limites"]["3h"]["atualizada_horas"], cfg["limites"]["3h"]["atencao_horas"]), (6, 12))
        f = next(x for x in cfg["fontes"] if x["id"] == "meta-stories")
        self.assertEqual(f["agendamento_por_dia"], 24)


class Avaliador(unittest.TestCase):
    def test_cadencia_regular_atende_os_criterios(self):
        runs = [run(h) for h in range(0, 168)]
        m = av.analisar_execucoes(runs, T0, T0 + dt.timedelta(days=7), 24)
        self.assertEqual((m["agendadas"], m["cobertura_agendada"], m["intervalo_maximo_h"], m["falhas"]), (168, 1.0, 1.0, 0))
        crit = {c["criterio"]: c["estado"] for c in av.avaliar(m)}
        self.assertEqual(crit["cobertura_agendada"], "atende"); self.assertEqual(crit["intervalo_maximo_h"], "atende")

    def test_agendador_descartando_execucoes_nao_atende(self):
        runs = [run(h) for h in range(0, 168, 8)]
        m = av.analisar_execucoes(runs, T0, T0 + dt.timedelta(days=7), 24)
        crit = {c["criterio"]: c["estado"] for c in av.avaliar(m)}
        self.assertLess(m["cobertura_agendada"], 0.7); self.assertEqual(m["intervalo_maximo_h"], 8)
        self.assertEqual(crit["cobertura_agendada"], "NAO atende"); self.assertEqual(crit["intervalo_maximo_h"], "NAO atende")

    def test_falha_e_cancelamento_sao_contados_separadamente_e_manual_nao_conta_como_agendado(self):
        runs = [run(0), run(1, "failure"), run(2, "cancelled"), run(3, evento="workflow_dispatch"), run(4, status="in_progress", conclusao=None)]
        m = av.analisar_execucoes(runs, T0, T0 + dt.timedelta(days=1), 24)
        self.assertEqual((m["falhas"], m["cancelamentos"], m["agendadas"], m["execucoes"]), (1, 1, 3, 4))

    def test_intervalo_acima_de_24h_e_detectado(self):
        m = av.analisar_execucoes([run(0), run(30)], T0, T0 + dt.timedelta(days=3), 24)
        self.assertEqual((m["intervalos_acima_12h"], m["intervalos_acima_24h"]), (1, 1))

    def test_sem_dados_nao_vira_aprovacao(self):
        crit = {c["criterio"]: c["estado"] for c in av.avaliar({})}
        self.assertTrue(all(v == "sem dados" for v in crit.values()))

    def test_historico_preservado_detecta_reescrita(self):
        doc = json.loads((ROOT / "dados/stories.json").read_text(encoding="utf-8"))
        novo = copy.deepcopy(doc)
        self.assertTrue(av.historico_preservado(doc, novo))
        novo["runs"].append(copy.deepcopy(novo["runs"][-1]))                     # acrescentar e valido
        self.assertTrue(av.historico_preservado(doc, novo))
        k = next(iter(novo["stories"])); novo["stories"][k]["snapshots"][0]["run_id"] = "alterado"   # reescrever nao
        self.assertFalse(av.historico_preservado(doc, novo))
        del novo["stories"][k]
        self.assertFalse(av.historico_preservado(doc, novo))

    def test_inventario_real_respeita_um_snapshot_por_story_por_execucao_e_orcamento(self):
        doc = json.loads((ROOT / "dados/stories.json").read_text(encoding="utf-8"))
        m = av.analisar_inventario(doc, dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc), dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc))
        self.assertLessEqual(m["snapshots_por_story_execucao"], 1)
        self.assertEqual(m["execucoes_no_orcamento"], 0)
        self.assertLessEqual(m["latencia_max_h"], 24)


class Conciliacao(unittest.TestCase):
    """Conciliacao por ID entre Meta e Metricool: uniao, sem somar metricas duplicadas."""

    def test_uniao_por_id_nos_dados_reais(self):
        meta = json.loads((ROOT / "dados/stories.json").read_text(encoding="utf-8"))["stories"]
        metricool = {}
        for f in sorted((ROOT / "historico/data").glob("metricool-stories-*-q*.json")):
            for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
                metricool[r["id"]] = r
        compilado = [r for q in ss.compile_stories(ROOT) for r in q["records"]]
        ids = [r["id"] for r in compilado]
        self.assertEqual(len(ids), len(set(ids)), "nenhum ID duplicado")
        # (a ponta do consolidado historico pode excluir periodos ja consolidados; os dados atuais sao do 2026 Q4)
        self.assertEqual(set(ids), set(meta) | set(metricool))
        so_meta, so_metricool, ambos = set(meta) - set(metricool), set(metricool) - set(meta), set(meta) & set(metricool)
        self.assertEqual(len(ids), len(so_meta) + len(so_metricool) + len(ambos))
        origem = {r["id"]: r["provenance"] for r in compilado}
        self.assertTrue(all(origem[i]["source"] == "meta_stories" for i in so_meta | ambos))
        self.assertTrue(all(origem[i]["source"] == "metricool_stories" and origem[i].get("date_estimated_from_metricool") for i in so_metricool))

    def test_precedencia_de_campos_sem_soma(self):
        por_id = {r["id"]: r for q in ss.compile_stories(ROOT) for r in q["records"]}
        meta = json.loads((ROOT / "dados/stories.json").read_text(encoding="utf-8"))["stories"]
        for r in por_id.values():
            m = r["metrics"]
            if r["provenance"]["source"] == "metricool_stories":
                self.assertIsNone(m["views"]); self.assertIsNone(m["reach"])      # n/d, nunca zero inventado
            else:
                self.assertEqual(r["date"], meta[r["id"]]["publication_date_brt"])  # data: Meta e a autoridade
                self.assertEqual(r["published_at"], meta[r["id"]]["published_at"])
        ambos = [r for r in por_id.values() if r["provenance"].get("metricool") and r["provenance"]["source"] == "meta_stories"]
        self.assertGreater(len(ambos), 0)
        self.assertTrue(all(r["metrics"]["views"] is not None for r in ambos if r["metrics"]["views"] is not None))
        # views (Meta) e impressions (Metricool) sao campos distintos e coexistem sem serem somados ou sobrescritos
        self.assertTrue(any(r["metrics"]["views"] is not None and r["metrics"]["impressions"] is not None and r["metrics"]["views"] != r["metrics"]["impressions"] for r in ambos))

    def test_datas_brt_coincidem_entre_as_fontes_para_ids_comuns(self):
        import zoneinfo
        z = zoneinfo.ZoneInfo("America/Sao_Paulo")
        meta = json.loads((ROOT / "dados/stories.json").read_text(encoding="utf-8"))["stories"]
        for f in sorted((ROOT / "historico/data").glob("metricool-stories-*-q*.json")):
            for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
                if r["id"] in meta:
                    t = dt.datetime.strptime(r["timestamp_utc"], "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc)
                    self.assertEqual(t.astimezone(z).date().isoformat(), meta[r["id"]]["publication_date_brt"], r["id"])

    def test_conciliacao_identifica_ausentes_do_inventario_meta(self):
        inv = json.loads((ROOT / "dados/stories.json").read_text(encoding="utf-8"))
        linhas = [{"id": "999", "timestamp_utc": "20261212120000"}, {"id": next(iter(inv["stories"])), "timestamp_utc": "20261212130000"}]
        r = av.conciliar(inv, linhas, dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc), dt.datetime(2026, 12, 31, tzinfo=dt.timezone.utc))
        self.assertEqual((r["metricool_na_janela"], r["ausentes_no_inventario_meta"], r["ids_ausentes"]), (2, 1, ["999"]))


if __name__ == "__main__":
    unittest.main()
