"""Migração 007: search_path fixo nas funções inst_*, sem alterar privilégios nem resultados."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from institucional_pg import PgTestCase  # noqa: E402

FUNCS = """select p.oid::regprocedure::text, p.proconfig, p.proacl::text, p.prosecdef, p.provolatile
           from pg_proc p join pg_namespace n on n.oid=p.pronamespace
           where n.nspname in ('inst_raw','inst_core','inst_hom') and p.prokind='f' order by 1"""


class SearchPath(PgTestCase):
    def test_todas_as_funcoes_tem_search_path_fixo(self):
        self.cur.execute(FUNCS)
        rows = self.cur.fetchall()
        self.assertGreaterEqual(len(rows), 28)
        for sig, cfg, _acl, secdef, _vol in rows:
            self.assertTrue(cfg and any(c.startswith("search_path=") for c in cfg), sig)
            self.assertIn("pg_catalog", cfg[0], sig)
            self.assertTrue(cfg[0].rstrip().endswith("pg_temp"), sig)
            self.assertFalse(secdef, sig)          # nenhuma função passou a SECURITY DEFINER

    def test_reaplicar_migracoes_mantem_search_path_e_privilegios(self):
        self.cur.execute(FUNCS); antes = self.cur.fetchall()
        self.db.apply_migrations(self.conn)
        self.cur.execute(FUNCS); depois = self.cur.fetchall()
        self.assertEqual(antes, depois)

    def test_funcoes_continuam_funcionando_com_search_path_de_sessao_hostil(self):
        self.cur.execute("create schema if not exists hostil")
        self.cur.execute("set local search_path = hostil")
        self.cur.execute("select inst_core.can_aggregate('views_account','tempo'), inst_core.can_aggregate('account_reach_unique','tempo')")
        self.assertEqual(self.cur.fetchone(), (True, False))
        self.cur.execute("select status from inst_core.consolidate_publications('facebook','views', date '2025-03-01', date '2025-03-31')")
        self.assertEqual(self.cur.fetchone()[0], "inventario_vazio")
