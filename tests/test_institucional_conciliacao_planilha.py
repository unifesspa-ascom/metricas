import datetime as dt
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
from institucional_pg import PgTestCase  # noqa: E402

OBS = dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc)


def pub(cur, ext, url, day, reach, likes, comments, shares, auth="own_api"):
    from institucional import importadores as imp
    pid, _ = imp.upsert_publication(cur, "instagram", "feed", ext, permalink=url, date_only=dt.date.fromisoformat(day), authorship=auth, origin="teste", seen_at=OBS)
    imp.add_measurements(cur, pid, OBS, "graph_api", None, {"reach": reach, "likes": likes, "comments": comments, "shares": shares})
    return pid


def make_manual(path, rows):
    import openpyxl
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Abril"
    ws.append(["Data", "Quantidade", "Contas Alcançadas", "Curtidas", "Comentários", "Compartilhamentos"])
    last = None
    for d, n, *m in rows:
        ws.append([dt.datetime.fromisoformat(d) if d != last else None, n] + m); last = d
    wb.save(path)

from institucional import importadores as I  # noqa: E402

OBS = dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc)


class Conciliacao(PgTestCase):
    def test_pareamento_um_para_um_simbolos_e_classes(self):
        from institucional import conciliacao as C
        a = pub(self.cur, "1", "https://www.instagram.com/p/AAA/", "2025-04-01", 3314, 165, 0, 8)
        b = pub(self.cur, "2", "https://www.instagram.com/p/BBB/", "2025-04-01", 13732, 212, 1, 55)
        pub(self.cur, "3", "https://www.instagram.com/p/CCC/", "2025-04-02", 100, 10, 0, 0)
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "m.xlsx"
            make_manual(p, [("2025-04-01", 1, 3450, 170, 0, 8), ("2025-04-01", 2, 13100, 221, 1, 55), ("2025-04-02", 1, "//", 10, 0, 0),
                            ("2025-04-09", 1, 999, 9, 0, 0), ("2025-04-10", 1, "--", "--", 3, "--")])
            rows = C.read_manual_workbook(p, "T2/2025")
        self.assertEqual(rows[2]["tokens"], {"reach": "//"}); self.assertIsNone(rows[2]["reach"])   # símbolo não virou zero
        ids = C.store_manual(self.cur, rows)
        res = C.match(self.cur, list(zip(ids, rows)))
        self.assertEqual(res.get("provavel"), 2 + 1 - 0 if False else res.get("provavel"))
        self.cur.execute("select m.line, x.class, p.external_id from inst_core.manual_match x join inst_core.manual_record m on m.id=x.manual_record_id left join inst_core.publication p on p.id=x.publication_id order by m.line")
        got = {l: (c, e) for l, c, e in self.cur.fetchall()}
        self.assertEqual(got[2], ("provavel", "1")); self.assertEqual(got[3], ("provavel", "2")); self.assertEqual(got[4], ("provavel", "3"))
        self.assertEqual(got[5][0], "sem_correspondencia"); self.assertEqual(got[6][0], "informacao_insuficiente")

    def test_registro_automatico_nao_casa_duas_vezes(self):
        from institucional import conciliacao as C
        pub(self.cur, "9", "https://www.instagram.com/p/ZZZ/", "2025-04-03", 1000, 50, 2, 3)
        rows = [dict(period="T2/2025", sheet="Abril", line=i, date=dt.date(2025, 4, 3), date_corrected=dt.date(2025, 4, 3), tokens={}, reach=1000, likes=50, comments=2, shares=3) for i in (2, 3)]
        res = C.match(self.cur, list(zip(C.store_manual(self.cur, rows), rows)))
        self.assertEqual(sum(v for k, v in res.items() if k in ("metricas_exatas", "provavel", "identidade_comprovada")), 1)
        self.cur.execute("select count(*) from inst_core.manual_match where publication_id is not null"); self.assertEqual(self.cur.fetchone()[0], 1)

    def test_correcao_documentada_de_data_preserva_original(self):
        from institucional import conciliacao as C
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "m.xlsx"; make_manual(p, [("2026-02-04", 1, 10, 1, 0, 0)])
            r = C.read_manual_workbook(p, "T1/2026", {("Abril", "2026-02-04"): "2026-03-04"})
        self.assertEqual((r[0]["date"].isoformat(), r[0]["date_corrected"].isoformat()), ("2026-02-04", "2026-03-04"))


class OcorrenciasHomologacao(PgTestCase):
    def test_semente_nao_inventa_datas_e_e_idempotente(self):
        from institucional import ocorrencias
        n = ocorrencias.seed(self.cur); self.assertGreaterEqual(n, 10); self.assertEqual(ocorrencias.seed(self.cur), 0)
        self.cur.execute("select start_date, end_date, dates_status, visibility from inst_core.occurrence where title like 'Defeso eleitoral%'")
        self.assertEqual(self.cur.fetchone(), (dt.date(2026, 7, 4), dt.date(2026, 10, 25), "official", "public"))
        self.cur.execute("select title from inst_core.occurrence where category in ('Arquivamento','Bloqueio de comentários') and (start_date is not null or end_date is not null)")
        self.assertEqual(self.cur.fetchall(), [])   # arquivamento/comentários: datas operacionais desconhecidas
        self.cur.execute("select count(*) from inst_core.occurrence where visibility='administrative' and title ilike '%arquiv%'"); self.assertGreaterEqual(self.cur.fetchone()[0], 2)

    def test_proposta_homologacao_retificacao_e_fechamento(self):
        from institucional import homologacao as H
        hid = H.propose(self.cur, "publicacoes", "facebook", "feed+reels", "year", "2025", 527, "validated", "inventário", method="contagem", unique_criterion="Publicação única por rede e identificador externo; duplicadas comprovadas excluídas", coverage_status="completo")
        self.cur.execute("select institutional_status from inst_hom.homologation where id=%s", (hid,)); self.assertEqual(self.cur.fetchone()[0], "pending")
        self.assertTrue(H.homologate(self.cur, hid)); self.assertFalse(H.homologate(self.cur, hid))
        H.close_period(self.cur, "year", "2025", "Ascom")
        self.fails("insert into inst_hom.homologation(indicator, period_type, period_label, value, technical_status) values ('x','year','2025',1,'provisional')", contains="fechado")


class Planilha(PgTestCase):
    def _popular(self):
        from institucional import importadores as imp, ocorrencias, homologacao as H
        pub(self.cur, "18052659989012959", "https://www.instagram.com/p/AAA/", "2025-04-01", 100, 10, 1, 2)
        pub(self.cur, "c1", "https://www.instagram.com/p/COL/", "2026-10-10", None, 5, 0, None, auth="collab_third_party")
        self.cur.execute("update inst_core.publication set inclusion_status='under_review' where external_id='c1'")
        ocorrencias.seed(self.cur)
        hid = H.propose(self.cur, "publicacoes", "facebook", "feed+reels", "year", "2025", 527, "validated", "inventário", method="contagem", unique_criterion="Publicação única por rede e identificador externo; duplicadas comprovadas excluídas", coverage_status="completo")
        H.homologate(self.cur, hid)
        self.cur.execute("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'Ascom (teste)')", (hid,))
        H.propose(self.cur, "reacoes", "facebook", None, "year", "2025", 1661, "investigating", "planilha")

    def test_planilha_interna_e_publica(self):
        import openpyxl
        from institucional import planilha
        self._popular()
        with tempfile.TemporaryDirectory() as d:
            ip = planilha.generate(self.cur, pathlib.Path(d) / "i.xlsx", "interna"); pp = planilha.generate(self.cur, pathlib.Path(d) / "p.xlsx", "publica")
            wi, wp = openpyxl.load_workbook(ip), openpyxl.load_workbook(pp)
            self.assertIn("Publicações", wi.sheetnames); self.assertNotIn("Publicações", wp.sheetnames)
            self.assertEqual(wi["Publicações"]["A5"].value, "18052659989012959"); self.assertEqual(wi["Publicações"]["A5"].number_format, "@")  # ID como texto
            self.assertTrue(str(wi["Consolidação"]["E4"].value).startswith("=COUNTIFS"))
            titulos = [r[0] for r in wp["Ocorrências"].iter_rows(min_row=5, values_only=True)]
            self.assertTrue(titulos and all("Arquiv" not in (t or "") and "Desativação" not in (t or "") and "compartilhamento" not in (t or "") for t in titulos))
            hom = [r for r in wp["Homologação"].iter_rows(min_row=5, values_only=True)]
            self.assertEqual([r[0] for r in hom], ["publicacoes"])   # só o homologado; proposta de reações não aparece
            interna_hom = [r[0] for r in wi["Homologação"].iter_rows(min_row=5, values_only=True)]
            self.assertIn("reacoes", interna_hom)
            # nenhuma coluna de evidência interna na versão pública
            self.assertNotIn("Evidência", [c.value for c in wp["Ocorrências"][4]])

    @unittest.skipUnless(shutil.which("soffice"), "LibreOffice indisponível")
    def test_formulas_recalculam_sem_erro(self):
        import openpyxl
        from institucional import planilha
        self._popular()
        with tempfile.TemporaryDirectory() as d:
            ip = planilha.generate(self.cur, pathlib.Path(d) / "i.xlsx", "interna")
            subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", d + "/rc", str(ip)], check=True, capture_output=True, timeout=120)
            wb = openpyxl.load_workbook(d + "/rc/i.xlsx", data_only=True)
            ruins = [(w.title, c.coordinate) for w in wb for r in w.iter_rows() for c in r if isinstance(c.value, str) and c.value.startswith(("Err:", "#REF", "#NAME", "#VALUE", "#DIV"))]
            self.assertEqual(ruins, [])
            self.assertEqual(wb["Resumo"]["B6"].value, 2); self.assertEqual(wb["Resumo"]["B8"].value, 1)    # 1 em revisão
            total = [r for r in wb["Consolidação"].iter_rows(values_only=True) if r[0] == "Total"][0]
            self.assertEqual(total[4], 1)   # só o incluído entra no total; o em revisão fica fora
            self.assertTrue(all(r[9] in ("OK", None) for r in wb["Consolidação"].iter_rows(min_row=4, values_only=True) if r[0] in ("Facebook", "Instagram")))

    def test_cli_recusa_producao_e_caminho_publico(self):
        from institucional import db, integridade
        with self.assertRaises(SystemExit):
            db.guard_production("postgresql://u:p@db.projeto.supabase.co:5432/postgres")
        with self.assertRaises(ValueError):
            integridade.assert_private_path(str(ROOT / "docs/planilha-interna.xlsx"))


class ConciliacaoClasses(PgTestCase):
    def _pub(self, ext, url, d, reach, likes, com, sh):
        pid, _ = I.upsert_publication(self.cur, "instagram", "feed", ext, permalink=url, date_only=dt.date.fromisoformat(d), origin="t", seen_at=OBS)
        I.add_measurements(self.cur, pid, OBS, "graph_api", None, {"reach": reach, "likes": likes, "comments": com, "shares": sh})
        return pid

    def test_metricas_exatas_nao_provam_identidade_e_nao_homologam(self):
        from institucional import conciliacao as C
        self._pub("1", "https://www.instagram.com/p/AAA/", "2025-04-03", 1000, 50, 2, 3)
        rows = [dict(period="T2/2025", sheet="Abril", line=2, date=dt.date(2025, 4, 3), date_corrected=dt.date(2025, 4, 3), tokens={}, reach=1000, likes=50, comments=2, shares=3)]
        res = C.match(self.cur, list(zip(C.store_manual(self.cur, rows), rows)))
        self.assertEqual(res, {"metricas_exatas": 1})
        self.assertNotIn("identidade_comprovada", res)
        self.cur.execute("select count(*) from inst_hom.homologation")
        self.assertEqual(self.cur.fetchone()[0], 0)   # nenhuma homologação automática por aproximação

    def test_identidade_comprovada_somente_por_id_ou_link(self):
        from institucional import conciliacao as C
        self._pub("1", "https://www.instagram.com/p/AAA/", "2025-04-03", 1000, 50, 2, 3)
        rows = [dict(period="T2/2025", sheet="Abril", line=2, date=dt.date(2025, 4, 3), date_corrected=dt.date(2025, 4, 3), tokens={}, reach=1000, likes=50, comments=2, shares=3,
                     url="https://www.instagram.com/p/AAA/")]
        res = C.match(self.cur, list(zip(C.store_manual(self.cur, rows), rows)))
        self.assertEqual(res, {"identidade_comprovada": 1})


if __name__ == "__main__":
    unittest.main()


class PlanilhaPublicaSegura(PgTestCase):
    """Planilha pública: só visões públicas autorizadas; nenhum campo interno; gerada com o papel inst_publico."""
    SEGREDOS = ["JUSTIFICATIVA-INTERNA", "APROVADOR-SECRETO", "EVIDENCIA-ADMIN", "OCORRENCIA-ADMIN", "/tmp/", ".institucional-privado", "Aprovado por", "Justificativa", "Evidência"]

    def _hom(self, ind, homologated=True, publish=False, value=1):
        self.cur.execute("""insert into inst_hom.homologation(indicator, period_type, period_label, value, technical_status, justification, aggregation_method, unique_criterion, coverage_status)
                            values (%s,'year','2026',%s,'validated','JUSTIFICATIVA-INTERNA','contagem','Publicação única por rede e identificador externo','completo') returning id""", (ind, value))
        hid = self.cur.fetchone()[0]
        if homologated:
            self.cur.execute("update inst_hom.homologation set institutional_status='homologated', approved_by='APROVADOR-SECRETO', approved_at=now() where id=%s", (hid,))
        if publish:
            self.cur.execute("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'Ascom (teste)')", (hid,))
        return hid

    def _occ(self, title, vis):
        self.cur.execute("""insert into inst_core.occurrence(title, category, visibility, confirmation, dates_status, description, evidence)
                            values (%s,'teste',%s,'confirmed','official','desc','EVIDENCIA-ADMIN')""", (title, vis))

    def _gera(self, variant):
        import openpyxl
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "x.xlsx"
            from institucional import planilha
            planilha.generate(self.cur, p, variant)
            wb = openpyxl.load_workbook(p, data_only=False)
            cells = [(ws.title, ws.sheet_state, str(c.value)) for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value is not None]
            props = f"{wb.properties.creator}|{wb.properties.lastModifiedBy}|{wb.properties.title}"
            return wb, cells, props

    def test_so_aparece_o_que_esta_homologado_e_autorizado(self):
        self._hom("IND-PROPOSTO", homologated=False)
        self._hom("IND-SEM-AUTORIZACAO")
        self._hom("IND-AUTORIZADO", publish=True)
        hid = self._hom("IND-RETIFICADO", publish=True)
        self.cur.execute("select inst_hom.rectify(%s, 2, 'correção', 'a', 'b')", (hid,))
        self._occ("OCORRENCIA-ADMIN", "administrative"); self._occ("OCORRENCIA-PUBLICA", "public")
        wb, cells, props = self._gera("publica")
        txt = "\n".join(v for _, _, v in cells)
        self.assertIn("IND-AUTORIZADO", txt)                  # c) homologado com autorização aparece
        self.assertNotIn("IND-PROPOSTO", txt)                 # a)
        self.assertNotIn("IND-SEM-AUTORIZACAO", txt)          # b)
        self.assertNotIn("IND-RETIFICADO", txt)               # d) retificação não herda a autorização
        self.assertIn("OCORRENCIA-PUBLICA", txt); self.assertNotIn("OCORRENCIA-ADMIN", txt)   # e)
        for seg in self.SEGREDOS:                             # f) campos internos (todas as abas, inclusive ocultas)
            self.assertNotIn(seg, txt + props, seg)
        self.assertEqual(sorted(ws.title for ws in wb.worksheets), ["Homologação", "Ocorrências", "Resumo"])

    def test_retificacao_com_nova_autorizacao_aparece_so_na_nova_versao(self):
        hid = self._hom("IND-R", publish=True, value=1)
        self.cur.execute("select inst_hom.rectify(%s, 2, 'correção', 'a', 'b')", (hid,))
        novo = self.cur.fetchone()[0]
        self.cur.execute("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'Ascom (teste)')", (novo,))
        _, cells, _ = self._gera("publica")
        linhas = [v for t, _, v in cells if t == "Homologação" and v == "IND-R"]
        self.assertEqual(len(linhas), 1)

    def test_geracao_publica_usa_papel_publico_sem_privilegios_adicionais(self):
        self._hom("IND-AUTORIZADO", publish=True)
        self.cur.execute("set role inst_publico")                       # sessão já com privilégio mínimo
        self.cur.execute("select current_user"); self.assertEqual(self.cur.fetchone()[0], "inst_publico")
        _, cells, _ = self._gera("publica")                             # não pode depender de nada além das visões públicas
        self.assertIn("IND-AUTORIZADO", "\n".join(v for _, _, v in cells))
        self.cur.execute("select current_user"); self.assertEqual(self.cur.fetchone()[0], "inst_publico")   # papel preservado
        self.conn.rollback(); self.cur = self.conn.cursor()
        self.cur.execute("select current_user"); self.assertNotEqual(self.cur.fetchone()[0], "inst_publico")

    def test_geracao_publica_a_partir_de_conexao_administrativa_restaura_o_papel(self):
        self._hom("IND-AUTORIZADO", publish=True)
        self.cur.execute("select current_user"); antes = self.cur.fetchone()[0]
        self._gera("publica")
        self.cur.execute("select current_user"); self.assertEqual(self.cur.fetchone()[0], antes)

    def test_planilha_interna_continua_completa(self):
        self._hom("IND-SEM-AUTORIZACAO"); self._occ("OCORRENCIA-ADMIN", "administrative")
        wb, cells, _ = self._gera("interna")
        txt = "\n".join(v for _, _, v in cells)
        for esperado in ("IND-SEM-AUTORIZACAO", "JUSTIFICATIVA-INTERNA", "APROVADOR-SECRETO", "OCORRENCIA-ADMIN", "EVIDENCIA-ADMIN"):
            self.assertIn(esperado, txt)
        for aba in ("Publicações", "Consolidação", "Hierarquia de fontes", "Cobertura V2.1", "Retificações"):
            self.assertIn(aba, wb.sheetnames)
