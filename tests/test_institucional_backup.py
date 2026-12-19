"""Backup institucional: política de retenção, criptografia/integridade e ensaio de restauração (banco temporário; sem credenciais reais)."""
import datetime as dt
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from institucional import backup as B  # noqa: E402

U = dt.timezone.utc


class RetencaoSegura(unittest.TestCase):
    def test_falha_de_envio_ou_conferencia_nunca_apaga_anteriores(self):
        antigos = [B.nome_arquivo(dt.datetime(2026, 1, 1, 3, tzinfo=U) + dt.timedelta(days=i)) for i in range(80)]
        novo = B.nome_arquivo(dt.datetime(2026, 12, 19, 3, tzinfo=U))
        self.assertEqual(B.plano_remocao(antigos, novo, verificado=True), [])                 # novo não está no destino
        self.assertEqual(B.plano_remocao(antigos + [novo], novo, verificado=False), [])       # presente, mas sem conferência
        r = B.plano_remocao(antigos + [novo], novo, verificado=True)
        self.assertTrue(0 < len(r) <= B.MAX_REMOCOES); self.assertNotIn(novo, r)

    def test_plano_via_cli_sem_verificacao_nao_remove(self):
        import tempfile
        antigos = [B.nome_arquivo(dt.datetime(2026, 1, 1, 3, tzinfo=U) + dt.timedelta(days=i)) for i in range(80)]
        f = pathlib.Path(tempfile.mkdtemp()) / "remoto.txt"; f.write_text("\n".join(antigos))
        raiz = pathlib.Path(__file__).resolve().parents[1]
        out = subprocess.run([sys.executable, "-B", "-m", "institucional", "plano-remocao", "--remotos", str(f), "--novo", antigos[-1]], cwd=raiz, capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.strip(), "")


class Retencao(unittest.TestCase):
    def nomes(self, dias, ini=dt.datetime(2026, 12, 19, 3, tzinfo=U)):
        return [B.nome_arquivo(ini - dt.timedelta(days=i)) for i in range(dias)]

    def test_mantem_30_diarias_e_12_mensais(self):
        n = self.nomes(400)
        r = B.politica_retencao(n)
        d = [B._data(x) for x in r["manter"]]
        self.assertEqual(sum(1 for x in d if x >= dt.datetime(2026, 11, 20, tzinfo=U)), 30)
        meses = {(x.year, x.month) for x in d}
        self.assertEqual(len(meses), 12)                            # um por mês nos 12 meses mais recentes (inclui o corrente)
        self.assertEqual(set(r["manter"]) | set(r["remover"]), set(n)); self.assertFalse(set(r["manter"]) & set(r["remover"]))

    def test_menos_de_30_nao_remove_nada_e_mais_recente_sempre_mantido(self):
        n = self.nomes(10)
        self.assertEqual(B.politica_retencao(n)["remover"], [])
        n = self.nomes(100)
        self.assertIn(max(n), B.politica_retencao(n)["manter"])

    def test_arquivos_fora_do_padrao_nunca_sao_removidos(self):
        r = B.politica_retencao(self.nomes(60) + ["anotacao-da-equipe.txt"])
        self.assertIn("anotacao-da-equipe.txt", r["manter"]); self.assertNotIn("anotacao-da-equipe.txt", r["remover"])

    def test_frescor_alerta_quando_backup_envelhece(self):
        agora = dt.datetime(2026, 12, 19, 12, tzinfo=U)
        self.assertTrue(B.frescor([agora - dt.timedelta(hours=20)], agora))
        self.assertFalse(B.frescor([agora - dt.timedelta(hours=40)], agora)); self.assertFalse(B.frescor([], agora))


@unittest.skipUnless(shutil.which("age") and shutil.which("age-keygen") and shutil.which("pg_dump"), "age/pg_dump indisponíveis")
class CriptografiaRestauracao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from institucional_pg import TempPostgres, available, _bin
        if not available():
            raise unittest.SkipTest("Postgres temporário indisponível")
        from institucional import db
        cls._bin = staticmethod(_bin)
        cls.pg = TempPostgres(); cls.dsn = cls.pg.start()
        cls.conn = db.connect(cls.dsn); db.apply_migrations(cls.conn); cls.cur = cls.conn.cursor()
        cls.cur.execute("insert into inst_core.occurrence(title,category,visibility) values ('Ocorrência de teste','teste','public')"); cls.conn.commit()
        cls.tmp = pathlib.Path(tempfile.mkdtemp())
        chave = subprocess.run(["age-keygen"], capture_output=True, text=True, check=True)
        cls.priv = cls.tmp / "chave-privada.txt"; cls.priv.write_text(chave.stdout)
        cls.pub = [l.split(": ")[1] for l in chave.stderr.splitlines() if l.startswith("Public key")][0]

    @classmethod
    def tearDownClass(cls):
        cls.conn.close(); cls.pg.stop(); shutil.rmtree(cls.tmp, ignore_errors=True)

    def _backup(self):
        env = dict(os.environ, PGPASSWORD="")
        args = ("-h", "127.0.0.1", "-p", str(self.pg.port), "-U", "postgres", "-d", "postgres")
        return B.executar(self.tmp / "saida", self.pub, pg_dump=self._bin("pg_dump"), pg_restore=self._bin("pg_restore"), conexao_args=args)

    def test_backup_criptografado_integro_e_restauravel(self):
        m = self._backup()
        arq = self.tmp / "saida" / m["arquivo"]
        self.assertTrue(B.verificar_arquivo(arq, m))
        self.assertNotIn(b"PGDMP", arq.read_bytes()[:8])                                   # conteúdo não é um dump legível
        self.assertFalse(list((self.tmp).glob("inst-bkp-*")))                              # dump bruto não fica em disco
        arq.write_bytes(arq.read_bytes() + b"x"); self.assertFalse(B.verificar_arquivo(arq, m))   # adulteração detectada
        arq.write_bytes(arq.read_bytes()[:-1])
        dec = self.tmp / "restaurar.dump"
        subprocess.run(["age", "-d", "-i", str(self.priv), "-o", str(dec), str(arq)], check=True)
        _bin = self._bin
        subprocess.run(["su", "postgres", "-c", f"{_bin('createdb')} -h 127.0.0.1 -p {self.pg.port} -U postgres restaurado"], check=True, capture_output=True)
        os.chmod(self.tmp, 0o755); os.chmod(dec, 0o644)
        papeis = pathlib.Path(__file__).resolve().parents[1] / "institucional/recuperacao/papeis.sql"          # passo 1 da restauração: papéis
        import psycopg2 as _pg
        _c = _pg.connect(f"host=127.0.0.1 port={self.pg.port} user=postgres dbname=restaurado"); _c.autocommit = True; _c.cursor().execute(papeis.read_text()); _c.close()
        subprocess.run(["su", "postgres", "-c", f"{_bin('pg_restore')} -h 127.0.0.1 -p {self.pg.port} -U postgres -d restaurado {dec}"], check=True, capture_output=True)
        import psycopg2
        r = psycopg2.connect(f"host=127.0.0.1 port={self.pg.port} user=postgres dbname=restaurado").cursor()
        acl = """select md5(string_agg(c.oid::regclass::text||coalesce(c.relacl::text,''), '|' order by c.oid::regclass::text)) from pg_class c
                 join pg_namespace n on n.oid=c.relnamespace where n.nspname like 'inst\\_%' and c.relkind in ('r','v','S')"""
        fns = """select md5(string_agg(p.oid::regprocedure::text||coalesce(p.proacl::text,'')||coalesce(p.proconfig::text,'')||md5(p.prosrc), '|' order by p.oid::regprocedure::text))
                 from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname like 'inst\\_%' and p.prokind='f'"""
        trg = "select count(*) from pg_trigger t join pg_class c on c.oid=t.tgrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname like 'inst\\_%' and not t.tgisinternal"
        for q in (acl, fns, trg):      # permissões, funções (corpo + search_path), gatilhos e visões/sequências sobrevivem à restauração
            r.execute(q); b = r.fetchone(); self.cur.execute(q); self.assertEqual(self.cur.fetchone(), b, q[:40])
        for t in ("inst_core.occurrence", "inst_core.metric_definition", "inst_hom.homologation"):
            r.execute(f"select count(*), coalesce(md5(string_agg(x::text,'|' order by x::text)),'') from {t} x"); b = r.fetchone()
            self.cur.execute(f"select count(*), coalesce(md5(string_agg(x::text,'|' order by x::text)),'') from {t} x"); self.assertEqual(self.cur.fetchone(), b, t)

    def test_exige_chave_publica_e_nunca_aceita_privada(self):
        with self.assertRaises(ValueError):
            B.executar(self.tmp / "x", "AGE-SECRET-KEY-1ABC")
        with self.assertRaises(ValueError):
            B.executar(self.tmp / "x", "")

    def test_manifesto_nao_contem_credenciais(self):
        m = self._backup(); s = json.dumps(m).lower()
        for proibido in ("password", "senha", "secret", "postgres://", "dsn"):
            self.assertNotIn(proibido, s)


if __name__ == "__main__":
    unittest.main()


class WorkflowInativo(unittest.TestCase):
    def setUp(self):
        w = pathlib.Path(__file__).resolve().parents[1] / ".github/workflows"
        self.texto = (w / "institucional-backup.yml").read_text(encoding="utf-8")
        self.retencao = (w / "institucional-backup-retencao.yml").read_text(encoding="utf-8")
        self.frescor = (w / "institucional-backup-frescor.yml").read_text(encoding="utf-8")

    def test_tres_workflows_sem_agendamento_ativo(self):
        import re
        for t in (self.texto, self.retencao, self.frescor):
            self.assertIsNone(re.search(r"^\s*schedule:", t, re.M))

    def test_credencial_de_envio_nao_apaga_e_frescor_e_independente(self):
        self.assertNotIn("deletefile", self.texto); self.assertNotIn("rclone delete", self.texto)
        self.assertIn("rclone check", self.texto)                                  # conferência do arquivo remoto
        self.assertIn("environment: backup-retencao", self.retencao); self.assertIn("deletefile", self.retencao)
        self.assertIn("--verificado", self.retencao)
        self.assertNotIn("needs:", self.frescor); self.assertNotIn("needs:", self.texto)   # alerta não depende do job de backup
        self.assertIn("Não foi possível ler o Drive", self.frescor)                  # falha de leitura também alerta

    def test_sem_agendamento_ativo_e_condicionado_a_variavel(self):
        import re
        self.assertIsNone(re.search(r"^\s*schedule:", self.texto, re.M))              # só comentado
        self.assertIn("vars.BACKUP_HABILITADO == 'sim'", self.texto)
        self.assertIn("workflow_dispatch", self.texto)

    def test_nenhuma_credencial_literal_e_chave_privada_nunca_referenciada(self):
        import re
        for padrao in (r"postgres(ql)?://\S+:\S+@", r"AGE-SECRET-KEY", r"sb_(publishable|secret)_", r"eyJ[A-Za-z0-9_-]{20,}", r"-----BEGIN"):
            self.assertIsNone(re.search(padrao, self.texto), padrao)
        self.assertNotIn("PRIVATE_KEY", self.texto.upper().replace("CHAVE_PRIVADA", ""))
        self.assertIn("secrets.INST_BACKUP_PGPASSWORD", self.texto)
