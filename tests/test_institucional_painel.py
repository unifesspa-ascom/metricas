import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from institucional_pg import PgTestCase  # noqa: E402
from test_institucional_metodologia import hom, UNICO  # noqa: E402
from institucional import painel, __main__ as cli  # noqa: E402


class ExportacaoPublica(PgTestCase):
    def publica(self, **kw):
        hid = hom(self.cur, **kw)
        self.cur.execute("insert into inst_hom.publication_decision(homologation_id, decided_by) values (%s,'Ascom')", (hid,))
        return hid

    def test_sem_dados_arquivo_vazio_e_valido(self):
        d = painel.exportar_publico(self.cur)
        self.assertEqual(d["indicadores"], []); painel.validar(d)

    def test_so_homologado_com_decisao_de_publicacao_sai(self):
        self.publica(ind="publicacoes", am="contagem", uc=UNICO, cs="completo", ts="validated", v=42)
        hom(self.cur, ind="seguidores", net="facebook", mk=None, am="contagem", uc=UNICO, cs="completo", ts="validated", v=99)   # homologado SEM decisão
        hom(self.cur, ind="pendente", st="pending", v=5)
        d = painel.exportar_publico(self.cur)
        self.assertEqual([i["indicador"] for i in d["indicadores"]], ["publicacoes"])
        self.assertEqual(d["indicadores"][0]["valor"], 42.0)

    def test_parcial_sai_com_cobertura_e_situacao(self):
        self.publica(ind="views", am="soma_entre_publicacoes", mk="views", cs="parcial", cov="Parcial: 10 de 100 publicações (10%)", ts="provisional", v=7)
        i = painel.exportar_publico(self.cur)["indicadores"][0]
        self.assertIn("Parcial", i["cobertura"]); self.assertEqual(i["situacao_tecnica"], "provisional")

    def test_campos_restritos_sem_camada_bruta(self):
        self.publica(ind="publicacoes", am="contagem", uc=UNICO, cs="completo", ts="validated")
        txt = painel.serializar(painel.exportar_publico(self.cur))
        for proibido in ("approved_by", "decided_by", "raw", "external", "source", "justification", "dsn", "password"):
            self.assertNotIn(proibido, txt.lower())
        d = json.loads(txt)
        self.assertEqual(set(d["indicadores"][0]), set(painel.CAMPOS))

    def test_validar_recusa_campo_extra(self):
        d = painel.exportar_publico(self.cur); d["indicadores"].append({**{k: None for k in painel.CAMPOS}, "approved_by": "x"})
        with self.assertRaises(ValueError):
            painel.validar(d)

    def test_exportacao_e_deterministica_e_nao_escreve_no_banco(self):
        self.publica(ind="publicacoes", am="contagem", uc=UNICO, cs="completo", ts="validated")
        from datetime import datetime, timezone
        t = datetime(2026, 12, 20, tzinfo=timezone.utc)
        self.assertEqual(painel.serializar(painel.exportar_publico(self.cur, t)), painel.serializar(painel.exportar_publico(self.cur, t)))
        self.cur.execute("select count(*) from inst_core.audit_log"); a = self.cur.fetchone()[0]
        painel.exportar_publico(self.cur)
        self.cur.execute("select count(*) from inst_core.audit_log"); self.assertEqual(self.cur.fetchone()[0], a)

    def test_papel_publico_le_o_que_o_exportador_le(self):
        self.publica(ind="publicacoes", am="contagem", uc=UNICO, cs="completo", ts="validated")
        self.cur.execute("set role inst_publico")
        try:
            self.assertEqual(len(painel.exportar_publico(self.cur)["indicadores"]), 1)
        finally:
            self.cur.execute("reset role")

    def test_cli_recusa_producao(self):
        with self.assertRaises(SystemExit):
            cli.main(["painel-export", "--dsn", "postgresql://u:p@db.x.supabase.co:5432/postgres", "--saida", "/tmp/x.json"])


if __name__ == "__main__":
    unittest.main()
