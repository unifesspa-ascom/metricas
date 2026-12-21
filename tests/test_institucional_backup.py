"""Backup institucional: política mensal/alertas, workflows-modelo seguros e ENSAIO COMPLETO de recuperação em bancos temporários isolados
(dados de demonstração e chaves age temporárias; nenhuma chave real, nenhuma conexão com produção)."""
import datetime as dt
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
from institucional import backup as B  # noqa: E402

U = dt.timezone.utc


class MensalEAlertas(unittest.TestCase):
    def test_mensal_so_cria_se_o_mes_ainda_nao_existe_e_recupera_pendencia(self):
        dia1 = dt.datetime(2026, 12, 1, 6, tzinfo=U); dia17 = dt.datetime(2026, 12, 17, 6, tzinfo=U)
        self.assertTrue(B.mensal_pendente([], dia1))
        self.assertTrue(B.mensal_pendente(["inst-202611.dump.age"], dia17))        # dia 1 falhou: o dia 17 recupera a pendência
        self.assertFalse(B.mensal_pendente(["inst-202611.dump.age", B.nome_mensal(dia17)], dia17))   # já existe: não duplica
        self.assertEqual(B.nome_mensal(dia17), "inst-202612.dump.age")

    def test_alertas_ausencia_falha_e_crescimento(self):
        base = {"agora": "2026-12-19T12:00:00+00:00", "ultimo_sucesso": "2026-12-19T06:20:00+00:00", "ultima_falha_sem_sucesso_posterior": False,
                "mensais": ["inst-202612.dump.age"], "repo_bytes": 10 << 20, "artefatos_bytes": 90 << 20}
        self.assertEqual(B.avaliar_estado(base), [])
        self.assertTrue(any("desatualizado" in a for a in B.avaliar_estado({**base, "ultimo_sucesso": "2026-12-17T06:00:00+00:00"})))
        self.assertTrue(any("Nenhum backup" in a for a in B.avaliar_estado({**base, "ultimo_sucesso": None})))
        self.assertTrue(any("falhou" in a for a in B.avaliar_estado({**base, "ultima_falha_sem_sucesso_posterior": True})))
        self.assertTrue(any("mensal" in a for a in B.avaliar_estado({**base, "mensais": []})))
        self.assertEqual([a for a in B.avaliar_estado({**base, "mensais": [], "agora": "2026-12-03T12:00:00+00:00", "ultimo_sucesso": "2026-12-03T06:00:00+00:00"})], [])   # antes do dia 5 ainda não alerta
        self.assertTrue(any("atenção" in a for a in B.avaliar_estado({**base, "repo_bytes": 350 << 20})))
        self.assertTrue(any("crítico" in a for a in B.avaliar_estado({**base, "repo_bytes": 900 << 20})))
        self.assertTrue(any("Artefatos" in a and "atenção" in a for a in B.avaliar_estado({**base, "artefatos_bytes": 200 << 20})))
        self.assertTrue(any("Artefatos" in a and "crítico" in a for a in B.avaliar_estado({**base, "artefatos_bytes": 350 << 20})))

    def test_frescor(self):
        agora = dt.datetime(2026, 12, 19, 12, tzinfo=U)
        self.assertTrue(B.frescor([agora - dt.timedelta(hours=20)], agora))
        self.assertFalse(B.frescor([agora - dt.timedelta(hours=40)], agora)); self.assertFalse(B.frescor([], agora))

    def test_cli_mensal_e_monitor(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        (tmp / "m.txt").write_text("inst-202611.dump.age\n")
        run = lambda *a: subprocess.run([sys.executable, "-B", "-m", "institucional", *a], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(run("mensal-pendente", "--existentes", str(tmp / "m.txt"), "--agora", "2026-12-17T06:00:00+00:00").stdout.strip(), "sim")
        (tmp / "m.txt").write_text("inst-202612.dump.age\n")
        self.assertEqual(run("mensal-pendente", "--existentes", str(tmp / "m.txt"), "--agora", "2026-12-17T06:00:00+00:00").stdout.strip(), "nao")
        (tmp / "e.json").write_text(json.dumps({"agora": "2026-12-19T12:00:00+00:00", "ultimo_sucesso": None, "mensais": [], "repo_bytes": 0, "artefatos_bytes": 0}))
        r = run("backup-monitor", "--estado", str(tmp / "e.json")); self.assertEqual(r.returncode, 1); self.assertIn("Nenhum backup", r.stdout)


class WorkflowsModelo(unittest.TestCase):
    def setUp(self):
        d = ROOT / "backup-repo/.github/workflows"
        self.arqs = {p.name: p.read_text(encoding="utf-8") for p in d.glob("*.yml")}
        import yaml
        self.docs = {n: yaml.safe_load(t) for n, t in self.arqs.items()}

    def test_dois_workflows_existem_e_estao_desativados(self):
        self.assertEqual(set(self.arqs), {"backup.yml", "monitor.yml"})
        for n, t in self.arqs.items():
            self.assertIsNone(re.search(r"^\s*schedule:", t, re.M), n)           # agendamento só comentado
            on = self.docs[n].get(True) or self.docs[n].get("on")
            self.assertEqual(set(on), {"workflow_dispatch"}, n)                 # nunca pull_request, push, pull_request_target, workflow_run
            self.assertIn("vars.BACKUP_HABILITADO == 'sim'", t)
            self.assertIn("github.repository == 'unifesspa-ascom/metricas-backup'", t)
            self.assertEqual(self.docs[n]["permissions"], {})                    # padrão: nenhuma permissão; cada job pede o mínimo

    def test_acoes_fixadas_por_sha(self):
        for n, t in self.arqs.items():
            usos = re.findall(r"uses:\s*(\S+)", t)
            self.assertTrue(usos, n)
            for u in usos:
                self.assertRegex(u, r"@[0-9a-f]{40}$", f"{n}: {u}")

    def test_segredos_somente_no_job_diario_e_permissoes_minimas(self):
        b = self.docs["backup.yml"]["jobs"]
        self.assertEqual(b["diario"]["permissions"], {"contents": "read"})
        self.assertEqual(b["mensal"]["permissions"], {"contents": "write"})
        self.assertNotIn("environment", b["diario"])                              # Environments indisponíveis em privado no plano gratuito
        cond = b["diario"]["if"]
        for trava in ("BACKUP_HABILITADO == 'sim'", "github.repository == 'unifesspa-ascom/metricas-backup'", "github.ref == 'refs/heads/main'"):
            self.assertIn(trava, cond)
        for n, d in self.docs.items():
            gat = d.get(True, d.get("on", {}))
            self.assertFalse({"pull_request", "pull_request_target", "push", "workflow_run"} & set(gat), n)
        texto_mensal = json.dumps(b["mensal"]); self.assertNotIn("secrets.", texto_mensal)
        self.assertNotIn("secrets.", json.dumps(self.docs["monitor.yml"]))
        self.assertEqual(self.docs["monitor.yml"]["jobs"]["monitorar"]["permissions"], {"contents": "read", "actions": "read", "issues": "write"})
        self.assertEqual(b["diario"]["steps"][0]["with"]["persist-credentials"], False)
        t = self.arqs["backup.yml"]
        for s in ("INST_BACKUP_PGHOST", "INST_BACKUP_PGPORT", "INST_BACKUP_PGUSER", "INST_BACKUP_PGPASSWORD"):
            self.assertIn(f"secrets.{s}", t)
        self.assertNotIn("GDRIVE", t); self.assertNotIn("rclone", t)
        self.assertNotIn("set -x", t)                                            # nunca eco de comandos com segredos

    def test_artefato_30_dias_validacao_e_mensal_idempotente(self):
        t = self.arqs["backup.yml"]
        self.assertIn("retention-days: 30", t); self.assertIn("if-no-files-found: error", t)
        self.assertIn("--validar-em", t); self.assertIn("verificar_arquivo", t)          # validado antes de ser considerado bem-sucedido
        self.assertIn("needs.diario.result == 'success'", t)                              # mensal só após diário válido
        self.assertIn('if [ -f "$DESTINO" ]', t)                                          # não duplica
        self.assertIn("CODIGO_METRICAS_SHA", t); self.assertIn("[0-9a-f]{40}", t)         # código de backup fixado em commit
        self.assertIn("concurrency", t)

    def test_nenhuma_credencial_literal_e_chave_privada_nunca_referenciada(self):
        for n, t in self.arqs.items():
            for padrao in (r"postgres(ql)?://\S+:\S+@", r"AGE-SECRET-KEY", r"sb_(publishable|secret)_", r"eyJ[A-Za-z0-9_-]{20,}", r"-----BEGIN"):
                self.assertIsNone(re.search(padrao, t), f"{n}: {padrao}")
            self.assertNotIn("PRIVATE_KEY", t.upper()); self.assertNotIn("CHAVE_PRIVADA", t.upper())

    def test_nao_ha_workflows_com_credenciais_de_backup_neste_repositorio(self):
        for p in (ROOT / ".github/workflows").glob("*.yml"):
            self.assertNotIn("INST_BACKUP", p.read_text(encoding="utf-8"), p.name)


def _ferramentas():
    from institucional_pg import available, _bin
    return available() and shutil.which("age") and shutil.which("age-keygen") and _bin("pg_dump") and _bin("pg_restore")


@unittest.skipUnless(_ferramentas(), "age/PostgreSQL indisponíveis")
class EnsaioDeRecuperacao(unittest.TestCase):
    """Origem (com dados de demonstração) -> pg_dump pelo login de backup -> restauração de prova -> age -> integridade -> decifra -> NOVO servidor sem
    nenhum papel -> recria papéis -> restaura -> compara tudo -> prova que as proteções continuam valendo."""

    @classmethod
    def setUpClass(cls):
        from institucional_pg import TempPostgres, _bin
        from institucional import db
        import psycopg2
        cls._bin, cls.psycopg2 = staticmethod(_bin), psycopg2
        cls.origem, cls.prova, cls.destino = TempPostgres(), TempPostgres(), TempPostgres()
        cls.dsn_o = cls.origem.start(); cls.dsn_p = cls.prova.start(); cls.dsn_d = cls.destino.start()
        cls.conn = db.connect(cls.dsn_o); db.apply_migrations(cls.conn); cls.cur = cls.conn.cursor()
        cls._demo()
        cls.cur.execute("create role inst_backup_login login in role inst_backup"); cls.conn.commit()
        cls.tmp = pathlib.Path(tempfile.mkdtemp()); os.chmod(cls.tmp, 0o755)
        k = subprocess.run(["age-keygen"], capture_output=True, text=True, check=True)
        cls.priv = cls.tmp / "chave-de-teste.txt"; cls.priv.write_text(k.stdout)
        cls.pub = [l.split(": ")[1] for l in k.stderr.splitlines() if l.startswith("Public key")][0]

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        for s in (cls.origem, cls.prova, cls.destino): s.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def _demo(cls):
        c = cls.cur
        c.execute("insert into inst_core.occurrence(title,category,visibility) values ('Demonstração','teste','public')")
        for i in range(1, 6):
            c.execute("insert into inst_core.publication(network,kind,external_id,published_date_belem,time_basis) values ('facebook','feed',%s,date '2025-03-01','date_only') returning id", (f"demo{i}",))
            pid = c.fetchone()[0]
            c.execute("insert into inst_core.measurement(publication_id,observed_at,source,metric,value,availability) values (%s, now(),'graph_api','views',%s,'observed')", (pid, i * 10))
        c.execute("""insert into inst_hom.homologation(indicator,network,period_type,period_label,value,technical_status,institutional_status,approved_by,approved_at,aggregation_method,unique_criterion,coverage_status,coverage)
                     values ('publicacoes','facebook','year','2025',5,'validated','homologated','T',now(),'contagem','Uma publicação por rede e ID externo','completo','100%')""")
        cls.conn.commit()

    def _env_backup(self):
        return dict(os.environ, PGUSER="inst_backup_login", PGHOST="127.0.0.1", PGPORT=str(self.origem.port), PGDATABASE="postgres", PGPASSWORD="")

    def _executar(self, validar=None):
        env = self._env_backup()
        args = ("-h", "127.0.0.1", "-p", str(self.origem.port), "-U", "inst_backup_login", "-d", "postgres")
        return B.executar(self.tmp / "saida", self.pub, pg_dump=self._bin("pg_dump"), pg_restore=self._bin("pg_restore"), conexao_args=args, validar=validar)

    def _validador(self):
        origem = self.psycopg2.connect(host="127.0.0.1", port=self.origem.port, user="inst_backup_login", dbname="postgres"); origem.set_session(readonly=True, autocommit=True)
        papeis = (ROOT / "institucional/recuperacao/papeis.sql").read_text(encoding="utf-8")
        return B.criar_validador(origem.cursor(), f"host=127.0.0.1 port={self.prova.port} user=postgres dbname=postgres", papeis, pg_restore=self._bin("pg_restore"))

    def test_ensaio_completo(self):
        # 1-3) dump com o papel de backup (somente leitura), restauração de prova, criptografia, integridade
        m = self._executar(validar=self._validador())
        self.assertTrue(m["validado_por_restauracao"])
        arq = self.tmp / "saida" / m["arquivo"]
        self.assertTrue(B.verificar_arquivo(arq, m))
        self.assertTrue(arq.read_bytes().startswith(b"age-encryption.org/v1"))
        self.assertFalse(list(pathlib.Path(os.environ.get("TMPDIR", "/tmp")).glob("inst-bkp-*")))      # dump bruto não fica em disco
        # 4) descriptografa com a chave temporária de teste
        dec = self.tmp / "restaurar.dump"
        subprocess.run(["age", "-d", "-i", str(self.priv), "-o", str(dec), str(arq)], check=True)
        # 5) servidor NOVO (sem papéis inst_*): recria os papéis e restaura
        d = self.psycopg2.connect(self.dsn_d); d.autocommit = True
        cd = d.cursor(); cd.execute("select count(*) from pg_roles where rolname like 'inst\\_%'"); self.assertEqual(cd.fetchone()[0], 0)
        cd.execute((ROOT / "institucional/recuperacao/papeis.sql").read_text(encoding="utf-8"))
        subprocess.run([self._bin("pg_restore"), "--no-owner", "-h", "127.0.0.1", "-p", str(self.destino.port), "-U", "postgres", "-d", "postgres", str(dec)], check=True, capture_output=True)
        # 6) compara dados, funções, permissões, índices, sequências, gatilhos, visões e restrições
        sig_o, sig_d = B.assinatura(self.cur), B.assinatura(cd)
        self.assertEqual(B.comparar(sig_o, sig_d), [])
        self.assertGreater(len(sig_o["indices"]), 50); self.assertGreater(len(sig_o["gatilhos"]), 30); self.assertGreaterEqual(len(sig_o["funcoes"]), 28)
        self.assertTrue(all("search_path" in f[2] for f in sig_o["funcoes"]))                           # 007 preservada
        self.assertTrue(any("inst_backup" in a[2] for a in sig_d["acl_relacoes"]))                       # 009 preservada
        self.assertTrue(any(t[:2] == ["inst_core", "measurement"] and "measurement_batch_idx" in t[2] for t in sig_d["indices"]))   # 008 preservada
        # 7) o comparador de fato detecta divergência (teste negativo)
        sig_alt = json.loads(json.dumps(sig_d)); sig_alt["dados:inst_core.measurement"][0] += 1
        self.assertEqual(B.comparar(sig_o, sig_alt), ["dados:inst_core.measurement"])
        # 8) sequências continuam de onde pararam
        cd.execute("select nextval('inst_core.publication_id_seq')"); prox = cd.fetchone()[0]
        self.assertGreater(prox, 5)
        # 9) proteções institucionais valem no banco restaurado
        r = self.psycopg2.connect(self.dsn_d); r.autocommit = True; rc = r.cursor()
        for sql in ("update inst_core.measurement set value=1", "delete from inst_core.publication", "truncate inst_core.publication",
                    "delete from inst_core.metric_definition", "update inst_core.metric_definition set definition='x'", "update inst_hom.homologation set value=99"):
            with self.assertRaises(self.psycopg2.Error, msg=sql): rc.execute(sql)
        rc.execute("grant inst_publico, inst_importador, inst_homologador, inst_leitor_admin, inst_backup to postgres with set true, inherit false")
        for papel, sql in (("inst_publico", "select 1 from inst_core.publication"), ("inst_publico", "select 1 from inst_raw.raw_record"), ("inst_backup", "insert into inst_core.occurrence(title,category,visibility) values ('x','x','public')"),
                           ("inst_backup", "delete from inst_core.publication"), ("inst_importador", "insert into inst_hom.homologation(indicator,period_type,period_label,technical_status) values ('x','year','2025','provisional')")):
            rc.execute(f"set role {papel}")
            with self.assertRaises(self.psycopg2.errors.InsufficientPrivilege, msg=f"{papel}: {sql}"): rc.execute(sql)
            rc.execute("reset role")
        rc.execute("set role inst_publico"); rc.execute("select count(*) from inst_hom.public_indicator"); self.assertEqual(rc.fetchone()[0], 0)   # sem decisão de publicação, nada público
        rc.execute("reset role")
        rc.execute("select inst_core.can_aggregate('account_reach_unique','tempo')"); self.assertFalse(rc.fetchone()[0])          # regras metodológicas continuam
        rc.execute("select status from inst_core.consolidate_publications('facebook','views', date '2025-03-01', date '2025-03-31')"); self.assertEqual(rc.fetchone()[0], "completo")
        r.close(); d.close()

    def test_validador_recusa_e_nao_gera_arquivo_se_a_restauracao_diverge(self):
        def reprova(dump): raise RuntimeError("Restauração de prova divergente em: dados:x")
        saida = self.tmp / "saida"; antes = set(saida.glob("*")) if saida.exists() else set()
        with self.assertRaises(RuntimeError): self._executar(validar=reprova)
        self.assertEqual(set(saida.glob("*")) if saida.exists() else set(), antes)

    def test_login_de_backup_nao_escreve_na_origem(self):
        c = self.psycopg2.connect(host="127.0.0.1", port=self.origem.port, user="inst_backup_login", dbname="postgres"); c.autocommit = True
        for sql in ("insert into inst_core.occurrence(title,category,visibility) values ('x','x','public')", "update inst_core.measurement set value=1", "delete from inst_core.publication"):
            with self.assertRaises(self.psycopg2.Error, msg=sql): c.cursor().execute(sql)
        c.close()

    def test_exige_chave_publica_e_nunca_aceita_privada(self):
        for ruim in ("AGE-SECRET-KEY-1ABC", ""):
            with self.assertRaises(ValueError): B.executar(self.tmp / "x", ruim)

    def test_manifesto_nao_contem_credenciais(self):
        s = json.dumps(self._executar()).lower()
        for proibido in ("password", "senha", "secret", "postgres://", "dsn"):
            self.assertNotIn(proibido, s)


@unittest.skipUnless(shutil.which("node") and shutil.which("age") and shutil.which("age-keygen"), "node/age indisponíveis")
class FerramentaGerarChave(unittest.TestCase):
    """A página offline gera um par age compatível; a chave secreta é só do navegador e a página não faz nenhum acesso à rede."""
    def setUp(self):
        self.html = (ROOT / "backup-repo/ferramentas/gerar-chave-age.html").read_text(encoding="utf-8")

    def test_par_gerado_e_compativel_com_age(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        js = self.html.split("<script>")[1].split("</script>")[0]
        (tmp / "t.cjs").write_text("const fs=require('fs');const m={exports:{}};new Function('module','crypto',process.argv[4])(m,globalThis.crypto);"
                                   "m.exports.criar().then(k=>{fs.writeFileSync(process.argv[2],k.publica);fs.writeFileSync(process.argv[3],k.secreta+'\\n');});")
        subprocess.run(["node", str(tmp / "t.cjs"), str(tmp / "pub"), str(tmp / "sec"), js], check=True)
        pub, sec = (tmp / "pub").read_text().strip(), (tmp / "sec").read_text().strip()
        self.assertTrue(pub.startswith("age1")); self.assertTrue(sec.startswith("AGE-SECRET-KEY-1"))
        (tmp / "c.txt").write_text("conteudo de teste")
        subprocess.run(["age", "-r", pub, "-o", str(tmp / "c.age"), str(tmp / "c.txt")], check=True)
        r = subprocess.run(["age", "-d", "-i", str(tmp / "sec"), str(tmp / "c.age")], capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout, "conteudo de teste")
        shutil.rmtree(tmp, ignore_errors=True)

    def test_pagina_offline_sem_rede_e_sem_armazenamento(self):
        self.assertIn("default-src 'none'", self.html)                       # CSP bloqueia qualquer conexão externa
        for proibido in ("fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "localStorage", "sessionStorage", "http://", "https://"):
            self.assertNotIn(proibido, self.html)


if __name__ == "__main__":
    unittest.main()
