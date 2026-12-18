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
import decidir_publicacao_catalogo as dc  # noqa: E402
import stories_snapshot as ss  # noqa: E402

T0 = dt.datetime(2026, 12, 20, 0, 0, tzinfo=dt.timezone.utc)
iso = lambda h: (T0 + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(h, conclusao="success", evento="schedule", status="completed"):
    return {"created_at": iso(h), "run_started_at": iso(h), "updated_at": iso(h + 0.02), "event": evento, "status": status, "conclusion": conclusao}


def inv(h, status="complete", req=8):
    return {"id": f"r{h}", "started_at": iso(h + 0.005), "finished_at": iso(h + 0.01), "status": status, "requests_used": req,
            "request_limit": 100, "issues": []}


def ciclo(h, **kw):
    """Execucao do GitHub + coleta correspondente no inventario."""
    return run(h, **kw), inv(h)


def avaliar_janela(horas_ok, dias=7, extras_gh=(), extras_inv=(), previstas=24):
    gh = [run(h) for h in horas_ok] + list(extras_gh)
    iv = [inv(h) for h in horas_ok] + list(extras_inv)
    return av.analisar_execucoes(gh, T0, T0 + dt.timedelta(days=dias), previstas, iv)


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

    def test_catalogo_reage_a_coleta_de_stories_mas_coalesce_commits(self):
        cat = (ROOT / ".github/workflows/catalogo.yml").read_text(encoding="utf-8")
        bloco = cat.split("workflow_run:")[1].split("types:")[0]
        for nome in ("Observar stories do Instagram", "Atualizar Metricas", "Observacoes de conta Meta", "Auditoria cruzada das redes"):
            self.assertIn(nome, bloco)
        self.assertLess(cat.index("decidir_publicacao_catalogo.py"), cat.index("Publicar somente o catalogo"))
        self.assertIn("github.event.workflow_run.conclusion", cat)

    def test_painel_continua_com_limites_6_e_12_horas(self):
        cfg = json.loads((ROOT / "historico/interface/status-config.json").read_text(encoding="utf-8"))
        self.assertEqual((cfg["limites"]["3h"]["atualizada_horas"], cfg["limites"]["3h"]["atencao_horas"]), (6, 12))
        f = next(x for x in cfg["fontes"] if x["id"] == "meta-stories")
        self.assertEqual(f["agendamento_por_dia"], 24)


class Avaliador(unittest.TestCase):
    def test_cadencia_regular_atende_os_criterios(self):
        m = avaliar_janela(range(0, 168))
        self.assertEqual((m["previstas"], m["iniciadas"], m["validas"], m["falhas"]), (168, 168, 168, 0))
        self.assertEqual((m["cobertura_efetiva"], m["cobertura_agendamento"]), (1.0, 1.0))
        self.assertLessEqual(m["maior_intervalo_sem_coleta_valida_h"], 1.05)
        crit = {c["criterio"]: c["estado"] for c in av.avaliar(m)}
        self.assertEqual(crit["cobertura_efetiva"], "atende"); self.assertEqual(crit["maior_intervalo_sem_coleta_valida_h"], "atende")

    def test_regressao_138_horarias_seguidas_de_interrupcao_de_30_h(self):
        """Caso da revisao: 168 previstas, 138 execucoes seguidas e depois 30 h sem coleta."""
        m = avaliar_janela(range(0, 138))
        self.assertEqual(m["previstas"], 168)
        self.assertEqual(m["cobertura_efetiva"], round(138 / 168, 3))
        self.assertGreaterEqual(m["maior_intervalo_sem_coleta_valida_h"], 29.9)        # da ultima coleta ao fim da janela
        self.assertEqual(m["intervalos_acima_24h"], 1)
        crit = {c["criterio"]: c["estado"] for c in av.avaliar(m)}
        self.assertEqual(crit["maior_intervalo_sem_coleta_valida_h"], "NAO atende")
        self.assertEqual(crit["intervalos_acima_24h"], "NAO atende")
        self.assertEqual(crit["cobertura_efetiva"], "atende")        # a cobertura sozinha mascara a interrupcao: por isso ha 2 criterios

    def test_intervalo_entre_coletas_validas_e_borda_inicial(self):
        m = avaliar_janela([10, 11, 12, 50, 51])
        self.assertEqual(m["intervalos_acima_24h"], 2)     # inicio->10 h (10 h nao) ; 12->50 = 38 h ; 51->fim
        self.assertAlmostEqual(m["maior_intervalo_sem_coleta_valida_h"], 168 - 51.01, delta=0.1)

    def test_janela_sem_execucoes_e_um_unico_intervalo(self):
        m = av.analisar_execucoes([], T0, T0 + dt.timedelta(days=7), 24, [])
        self.assertEqual((m["validas"], m["iniciadas"], m["cobertura_efetiva"]), (0, 0, 0.0))
        self.assertEqual(m["maior_intervalo_sem_coleta_valida_h"], 168.0)
        self.assertEqual(m["intervalos_acima_24h"], 1)

    def test_janela_com_uma_unica_execucao_tem_dois_intervalos_de_borda(self):
        m = avaliar_janela([84])
        self.assertEqual(m["validas"], 1)
        self.assertAlmostEqual(m["maior_intervalo_sem_coleta_valida_h"], 84.0, delta=0.1)
        self.assertEqual(m["intervalos_acima_24h"], 2)

    def test_falha_cancelamento_e_interrompida_nao_sao_coletas_validas(self):
        gh = [run(1, "failure"), run(2, "cancelled"), run(3, status="in_progress", conclusao=None), run(4, "timed_out")]
        m = av.analisar_execucoes(gh, T0, T0 + dt.timedelta(days=1), 24, [])
        self.assertEqual((m["falhas"], m["cancelamentos"], m["interrompidas"], m["validas"], m["iniciadas"]), (2, 1, 1, 0, 4))
        self.assertEqual(m["cobertura_agendamento"], round(4 / 24, 3))      # o agendador iniciou 4...
        self.assertEqual(m["cobertura_efetiva"], 0.0)                         # ...mas nenhuma coleta valida
        self.assertEqual(m["maior_intervalo_sem_coleta_valida_h"], 24.0)

    def test_success_sem_publicacao_valida_nao_conta_como_coleta(self):
        m = av.analisar_execucoes([run(1), run(2)], T0, T0 + dt.timedelta(days=1), 24, [inv(1)])
        self.assertEqual((m["bem_sucedidas"], m["validas"], m["sem_publicacao_valida"]), (2, 1, 1))

    def test_coleta_parcial_nao_e_valida_e_e_contada_a_parte(self):
        gh = [run(1), run(2), run(3)]
        iv = [inv(1), inv(2, status="partial"), inv(3, status="failed")]
        m = av.analisar_execucoes(gh, T0, T0 + dt.timedelta(days=1), 24, iv)
        self.assertEqual((m["validas"], m["parciais"]), (1, 2))
        self.assertEqual(m["parciais_taxa"], round(2 / 3, 3))

    def test_execucao_manual_conta_como_valida_mas_nao_como_agendada(self):
        m = av.analisar_execucoes([run(1, evento="workflow_dispatch")], T0, T0 + dt.timedelta(days=1), 24, [inv(1)])
        self.assertEqual((m["validas"], m["agendadas_iniciadas"]), (1, 0))

    def test_registros_so_do_inventario_nao_contam_como_sucesso_do_agendamento(self):
        """Coletas completas sem execucao do GitHub correspondente servem a disponibilidade, nao ao agendamento."""
        m = av.analisar_execucoes([], T0, T0 + dt.timedelta(days=1), 24, [inv(h) for h in range(24)])
        self.assertEqual((m["completas_so_inventario"], m["completas_agendadas_vinculadas"], m["agendadas_iniciadas"]), (24, 0, 0))
        self.assertEqual(m["cobertura_efetiva"], 1.0)        # dados disponiveis
        self.assertEqual(m["sucesso_agendamento"], 0.0)      # nada provado como agendado
        self.assertEqual(m["cobertura_agendamento"], 0.0)

    def test_coletas_manuais_vinculadas_disponibilizam_dados_sem_contar_para_o_agendamento(self):
        gh = [run(h, evento="workflow_dispatch") for h in range(12)] + [run(h) for h in range(12, 24)]
        m = av.analisar_execucoes(gh, T0, T0 + dt.timedelta(days=1), 24, [inv(h) for h in range(24)])
        self.assertEqual((m["completas_manuais_vinculadas"], m["completas_agendadas_vinculadas"], m["completas_so_inventario"]), (12, 12, 0))
        self.assertEqual((m["cobertura_efetiva"], m["sucesso_agendamento"], m["cobertura_agendamento"]), (1.0, 0.5, 0.5))

    def test_categorias_somadas_fecham_com_as_execucoes_iniciadas(self):
        gh = [run(0), run(1, "failure"), run(2, "cancelled"), run(3, status="in_progress", conclusao=None), run(4), run(5, evento="workflow_dispatch")]
        iv = [inv(0), inv(4, status="partial"), inv(5), inv(9)]
        m = av.analisar_execucoes(gh, T0, T0 + dt.timedelta(days=1), 24, iv)
        self.assertEqual(m["iniciadas"], 6)
        self.assertEqual(m["falhas"] + m["cancelamentos"] + m["interrompidas"] + m["bem_sucedidas"], 6)
        self.assertEqual((m["completas_agendadas_vinculadas"], m["completas_manuais_vinculadas"], m["parciais"], m["completas_so_inventario"]), (1, 1, 1, 1))
        self.assertEqual(m["validas"], 3)

    def test_agendador_descartando_execucoes_nao_atende(self):
        m = avaliar_janela(range(0, 168, 8))
        crit = {c["criterio"]: c["estado"] for c in av.avaliar(m)}
        self.assertLess(m["cobertura_efetiva"], 0.7); self.assertEqual(crit["cobertura_efetiva"], "NAO atende")
        self.assertEqual(crit["maior_intervalo_sem_coleta_valida_h"], "NAO atende")

    def test_sem_dados_nao_vira_aprovacao(self):
        crit = av.avaliar({})
        self.assertTrue(all(c["estado"] == "sem dados" for c in crit))
        self.assertIn("INCONCLUSIVO", av.relatorio({}, crit))

    def test_relatorio_traz_os_campos_exigidos_e_separa_orcamento_interno_de_limite_da_meta(self):
        m = avaliar_janela(range(0, 24), dias=1)
        doc = json.loads((ROOT / "dados/stories.json").read_text(encoding="utf-8"))
        m.update(av.analisar_inventario(doc, dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc), dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc)))
        m.update(av.crescimento(1000, 4400, 1))
        txt = av.relatorio(m, av.avaliar(m))
        for campo in ("Execucoes agendadas previstas", "efetivamente iniciadas", "Execucoes manuais", "Concluidas com sucesso", "vinculadas a execucao agendada", "manuais vinculadas", "apenas no inventario", "Coletas completas publicadas", "Falhas", "Cancelamentos",
                      "Maior intervalo sem coleta valida", "Disponibilidade efetiva", "Sucesso do agendamento automatico", "Cobertura de agendamento", "Orcamento INTERNO",
                      "Uso dos limites reais da Meta", "Crescimento", "exclusivos da Meta", "exclusivos do Metricool", "preservado"):
            self.assertIn(campo, txt, campo)
        self.assertEqual(m["crescimento_stories_json_kb_dia"], round(3400 / 1024, 1))
        self.assertIn("indisponivel", m["uso_dos_limites_da_meta"])
        self.assertNotIn("2400", txt.replace(" ", ""))     # o teto interno diario nao e apresentado como quota da Meta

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
        self.assertEqual(m["erros_categoria_servico"], 0)
        self.assertEqual(m["orcamento_interno_por_execucao"], 100)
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


class DecisaoCatalogo(unittest.TestCase):
    """O catalogo atualiza a evidencia de stories sem um commit/build por coleta horaria e sem atrasar falhas."""

    def cat(self, gerado, conclusao="success", estado="ok", extra=None, bytes_=100, ocorr=(), coleta=None, valido=True):
        c = {"gerado_em": gerado, "execucoes": {"obtido_em": gerado, "workflows": {"update-stories.yml": {
            "estado": estado, "ocorrencias": list(ocorr), "ultima_conclusiva": {"conclusao": conclusao, "em": gerado}}, "outro.yml": {"estado": "ok"}}},
            "supabase": {"obtido_em": gerado}, "arquivos": [{"caminho": "dados/stories.json", "bytes": bytes_, "registros": bytes_, "coletado_em": gerado, "json_valido": valido,
                          "estrutura": {"valida": valido, "problemas": []},
                          "coleta": coleta or {"status": "complete", "listing_status": "complete", "pagination_status": "exhausted", "insights_status": "complete"}},
                         {"caminho": "x", "bytes": 1}]}
        if extra:
            c.update(extra)
        return c

    def dec(self, antigo, novo, agora_h, conclusao="success", evento="workflow_run", wf=dc.WORKFLOW_STORIES):
        agora = dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc) + dt.timedelta(hours=agora_h)
        return dc.decidir(antigo, novo, evento, wf, conclusao, agora)

    def test_sucesso_de_rotina_recente_nao_gera_commit(self):
        ant = self.cat("2026-12-20T00:00:00Z"); nov = self.cat("2026-12-20T01:00:00Z", bytes_=999)
        self.assertFalse(self.dec(ant, nov, 1)[0])

    def test_sucesso_com_evidencia_velha_publica(self):
        ant = self.cat("2026-12-20T00:00:00Z"); nov = self.cat("2026-12-20T02:10:00Z")
        self.assertTrue(self.dec(ant, nov, 2.2)[0])

    def test_falha_cancelamento_e_timeout_publicam_na_hora(self):
        ant = self.cat("2026-12-20T00:00:00Z")
        for c in ("failure", "cancelled", "timed_out"):
            nov = self.cat("2026-12-20T00:10:00Z", conclusao=c, estado="atencao")
            self.assertTrue(self.dec(ant, nov, 0.2, conclusao=c)[0], c)

    def test_recuperacao_apos_falha_publica_na_hora(self):
        ant = self.cat("2026-12-20T00:00:00Z", conclusao="failure", estado="atencao")
        nov = self.cat("2026-12-20T00:30:00Z")
        self.assertTrue(self.dec(ant, nov, 0.5)[0])

    def test_mudanca_de_estado_ou_ocorrencia_publica(self):
        ant = self.cat("2026-12-20T00:00:00Z")
        self.assertTrue(self.dec(ant, self.cat("2026-12-20T00:30:00Z", estado="atrasada"), 0.5)[0])
        self.assertTrue(self.dec(ant, self.cat("2026-12-20T00:30:00Z", ocorr=["x"]), 0.5)[0])

    def test_mudanca_em_outra_fonte_publica(self):
        ant = self.cat("2026-12-20T00:00:00Z"); nov = self.cat("2026-12-20T00:30:00Z")
        nov["arquivos"][1]["bytes"] = 2
        self.assertTrue(self.dec(ant, nov, 0.5)[0])

    def test_resultado_efetivo_da_coleta_publica_na_hora_mesmo_com_workflow_success(self):
        ok = {"status": "complete", "listing_status": "complete", "pagination_status": "exhausted", "insights_status": "complete"}
        parcial = dict(ok, status="partial", insights_status="partial")
        falho = dict(ok, status="failed", listing_status="failed")
        cenarios = {"complete->partial": (ok, parcial), "complete->failed": (ok, falho), "partial->complete": (parcial, ok),
                    "failed->complete": (falho, ok), "pagination": (ok, dict(ok, pagination_status="incomplete")),
                    "listing": (ok, dict(ok, listing_status="partial")), "insights": (ok, dict(ok, insights_status="failed"))}
        for nome, (a, n) in cenarios.items():
            ant = self.cat("2026-12-20T00:00:00Z", coleta=a); nov = self.cat("2026-12-20T01:00:00Z", coleta=n)
            self.assertTrue(self.dec(ant, nov, 1)[0], nome)

    def test_coleta_parcial_continua_publicando_enquanto_nao_se_recupera(self):
        parcial = {"status": "partial", "listing_status": "complete", "pagination_status": "exhausted", "insights_status": "partial"}
        ant = self.cat("2026-12-20T00:00:00Z", coleta=parcial); nov = self.cat("2026-12-20T00:30:00Z", coleta=parcial)
        self.assertTrue(self.dec(ant, nov, 0.5)[0])        # nao saudavel nunca e adiado

    def test_mudanca_de_integridade_do_arquivo_publica_na_hora(self):
        ant = self.cat("2026-12-20T00:00:00Z"); nov = self.cat("2026-12-20T01:00:00Z", valido=False)
        self.assertTrue(self.dec(ant, nov, 1)[0])
        self.assertTrue(self.dec(nov, ant, 1)[0])           # e a recuperacao tambem

    def test_so_a_rotina_saudavel_e_sem_mudanca_e_adiada(self):
        ant = self.cat("2026-12-20T00:00:00Z"); nov = self.cat("2026-12-20T01:00:00Z", bytes_=555)
        self.assertEqual(self.dec(ant, nov, 1)[0], False)

    def test_outros_eventos_mantem_o_comportamento_anterior(self):
        ant = self.cat("2026-12-20T00:00:00Z"); nov = self.cat("2026-12-20T00:10:00Z")
        self.assertTrue(self.dec(ant, nov, 0.2, evento="schedule")[0])
        self.assertTrue(self.dec(ant, nov, 0.2, wf="Atualizar Metricas")[0])

    def test_limite_de_idade_fica_abaixo_do_limite_do_painel(self):
        cfg = json.loads((ROOT / "historico/interface/status-config.json").read_text(encoding="utf-8"))
        # evidencia de stories no catalogo: ate INTERVALO_H + 1 h de coleta < 6 h (limite 'atualizada' do painel para a classe 3h)
        self.assertLess(dc.INTERVALO_H + 1 + 1, cfg["limites"]["3h"]["atualizada_horas"])



if __name__ == "__main__":
    unittest.main()
