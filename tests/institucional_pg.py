"""Postgres temporário para testes. Dispensado (skip) quando initdb/psycopg2 não existem."""
import glob
import os
import shutil
import socket
import subprocess
import tempfile
import unittest


def _bin(name):
    base = os.environ.get("INST_PG_BIN")      # permite fixar a versão do PostgreSQL (ex.: 17 no CI)
    if base and os.path.exists(os.path.join(base, name)):
        return os.path.join(base, name)
    for p in glob.glob("/usr/lib/postgresql/*/bin/" + name):
        return p
    return shutil.which(name)


class TempPostgres:
    def __init__(self):
        self.dir = tempfile.mkdtemp(prefix="inst-pg-")
        self.port = self._free_port()
        self.proc = None

    @staticmethod
    def _free_port():
        s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

    def start(self):
        initdb, pgctl = _bin("initdb"), _bin("pg_ctl")
        run = ["su", "postgres", "-c"] if os.geteuid() == 0 else None
        os.chmod(self.dir, 0o700)
        if run:
            shutil.chown(self.dir, "postgres")
            cmd = lambda c: subprocess.run(run + [c], check=True, capture_output=True)
        else:
            cmd = lambda c: subprocess.run(c, shell=True, check=True, capture_output=True)
        cmd(f"{initdb} -D {self.dir}/data -A trust -U postgres")
        cmd(f"{pgctl} -D {self.dir}/data -o '-p {self.port} -k {self.dir} -c listen_addresses=127.0.0.1 -c fsync=off' -w -l {self.dir}/log start")
        self.dsn = f"host=127.0.0.1 port={self.port} user=postgres dbname=postgres"
        self._cmd = cmd
        self._pgctl = pgctl
        return self.dsn

    def stop(self):
        try:
            self._cmd(f"{self._pgctl} -D {self.dir}/data -m immediate stop")
        finally:
            shutil.rmtree(self.dir, ignore_errors=True)


def available():
    try:
        import psycopg2  # noqa: F401
    except Exception:
        return False
    return bool(_bin("initdb") and _bin("pg_ctl"))


class PgTestCase(unittest.TestCase):
    """Cada classe recebe um cluster novo e o esquema aplicado."""
    pg = None

    @classmethod
    def setUpClass(cls):
        if not available():
            raise unittest.SkipTest("Postgres/psycopg2 indisponível")
        cls.pg = TempPostgres()
        try:
            dsn = cls.pg.start()
        except Exception as exc:  # ambiente sem permissão para iniciar o servidor
            raise unittest.SkipTest(f"Não foi possível iniciar Postgres de teste: {exc}")
        import sys, pathlib
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
        from institucional import db
        cls.db = db
        cls.conn = db.connect(dsn)
        cls.conn.autocommit = False
        db.apply_migrations(cls.conn)

    @classmethod
    def tearDownClass(cls):
        if cls.pg:
            try:
                cls.conn.close()
            finally:
                cls.pg.stop()

    def setUp(self):
        self.conn.rollback()
        self.cur = self.conn.cursor()

    def tearDown(self):
        self.conn.rollback()

    def fails(self, sql, args=None, contains=None):
        """Executa e espera erro do banco; reverte a transação."""
        import psycopg2
        with self.assertRaises(psycopg2.Error) as ctx:
            self.cur.execute(sql, args)
        self.conn.rollback(); self.cur = self.conn.cursor()
        if contains:
            self.assertIn(contains, str(ctx.exception))
