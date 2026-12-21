"""PR de reducao de permissoes: estrutura dos workflows, artefatos intermediarios e publicacao isolada."""
import contextlib, copy, datetime as dt, io, json, os, pathlib, subprocess, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import yaml
import account_observations as a
import catalogo_artefato as c

ROOT = pathlib.Path(__file__).resolve().parent.parent
def wf(name): return yaml.safe_load((ROOT / ".github/workflows" / name).read_text(encoding="utf-8"))
def steps_text(job): return json.dumps(job.get("steps", []))
def uses(job): return [s.get("uses", "") for s in job["steps"]]

class AccountWorkflowStructure(unittest.TestCase):
    def setUp(self): self.w = wf("update-account-observations.yml"); self.jobs = self.w["jobs"]
    def test_no_workflow_level_permissions(self):
        self.assertEqual(self.w["permissions"], {})
    def test_only_publisher_writes(self):
        self.assertEqual(set(self.jobs), {"coletar", "publicar"})
        self.assertEqual(self.jobs["coletar"]["permissions"], {"contents": "read"})
        self.assertEqual(self.jobs["publicar"]["permissions"], {"contents": "write"})
    def test_meta_credentials_only_in_collector(self):
        self.assertIn("FB_PAGE_ACCESS_TOKEN", steps_text(self.jobs["coletar"]))
        self.assertNotIn("FB_PAGE", steps_text(self.jobs["publicar"]))
        self.assertNotIn("secrets.", steps_text(self.jobs["publicar"]))
    def test_collector_has_no_github_token_or_publish(self):
        t = steps_text(self.jobs["coletar"])
        self.assertNotIn("GITHUB_TOKEN", t); self.assertNotIn("github.token", t); self.assertNotIn(" publish ", t)
    def test_credentials_not_persisted_and_checkout_pinned(self):
        for j in self.jobs.values():
            co = [s for s in j["steps"] if s.get("uses", "").startswith("actions/checkout@")][0]
            self.assertEqual(co["with"]["persist-credentials"], False); self.assertRegex(co["uses"], r"@[0-9a-f]{40}$")
    def test_publisher_depends_on_collector_and_runs_only_with_candidate(self):
        p = self.jobs["publicar"]
        self.assertEqual(p["needs"], "coletar"); self.assertIn("candidato == 'sim'", p["if"]); self.assertIn("refs/heads/main", p["if"])
    def test_artifact_is_only_candidate_with_short_retention(self):
        up = [s for s in self.jobs["coletar"]["steps"] if "upload-artifact" in s.get("uses", "")]
        self.assertEqual(len(up), 1)
        self.assertTrue(up[0]["with"]["path"].endswith("account-data/candidate.json")); self.assertEqual(up[0]["with"]["retention-days"], 1)
    def test_concurrency_frequency_and_triggers_preserved(self):
        self.assertEqual(self.w["concurrency"], {"group": "account-observation", "cancel-in-progress": False})
        on = self.w[True] if True in self.w else self.w["on"]
        self.assertEqual(on["schedule"], [{"cron": "47 13 * * *"}])
        self.assertEqual(sorted(on), ["push", "schedule", "workflow_dispatch"])
    def test_collector_still_runs_offline_tests_and_single_collect(self):
        t = steps_text(self.jobs["coletar"])
        self.assertIn("test_account_observations.py", t); self.assertEqual(t.count("account_observations.py collect"), 1)

class CatalogoWorkflowStructure(unittest.TestCase):
    def setUp(self): self.w = wf("catalogo.yml"); self.jobs = self.w["jobs"]
    def test_permissions(self):
        self.assertEqual(self.w["permissions"], {})
        self.assertEqual(set(self.jobs), {"gerar", "publicar"})
        self.assertEqual(self.jobs["gerar"]["permissions"], {"contents": "read", "actions": "read"})
        self.assertEqual(self.jobs["publicar"]["permissions"], {"contents": "write"})
    def test_generator_cannot_push(self):
        t = steps_text(self.jobs["gerar"]); self.assertNotIn("git push", t); self.assertNotIn("extraheader", t)
    def test_publisher_does_not_run_generator_or_api_reads(self):
        t = steps_text(self.jobs["publicar"]); self.assertNotIn("gerar_catalogo.py", t); self.assertNotIn("GITHUB_REPOSITORY: ${{ github.repository }}\n        run: python -B -X utf8", t)
    def test_no_persisted_credentials(self):
        for j in self.jobs.values():
            co = [s for s in j["steps"] if s.get("uses", "").startswith("actions/checkout@")][0]
            self.assertEqual(co["with"]["persist-credentials"], False)
    def test_triggers_and_concurrency_preserved(self):
        on = self.w[True] if True in self.w else self.w["on"]
        self.assertEqual(sorted(on), ["push", "schedule", "workflow_dispatch", "workflow_run"])
        self.assertEqual(on["schedule"], [{"cron": "11 */3 * * *"}])
        self.assertEqual(self.w["concurrency"], {"group": "catalogo", "cancel-in-progress": False})
    def test_publisher_scope_guard_and_artifact(self):
        t = steps_text(self.jobs["publicar"])
        self.assertIn("catalogo_artefato.py publicar", t); self.assertIn("--base", t)
        up = [s for s in self.jobs["gerar"]["steps"] if "upload-artifact" in s.get("uses", "")][0]
        self.assertTrue(up["with"]["path"].endswith("catalogo/catalogo.json"))

class CandidateInspection(unittest.TestCase):
    def doc(self): return json.loads((ROOT / "dados/contas.json").read_text(encoding="utf-8"))
    def put(self, doc=None, raw=None, extra=None):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "candidate.json").write_bytes(raw if raw is not None else json.dumps(doc if doc is not None else self.doc()).encode())
        if extra: (d / extra).write_text("x")
        return d
    def test_accepts_valid_candidate(self): self.assertEqual(a.inspect(self.put()), self.doc())
    def test_rejects_extra_file_and_missing(self):
        with self.assertRaises(Exception): a.inspect(self.put(extra="outro.txt"))
        with self.assertRaises(Exception): a.inspect(pathlib.Path(tempfile.mkdtemp()))
    def test_rejects_oversize_and_invalid_schema(self):
        with self.assertRaises(Exception): a.inspect(self.put(raw=b" " * (a.MAX_CANDIDATE_BYTES + 1)))
        bad = self.doc(); bad["observations"][-1]["extra"] = 1
        with self.assertRaises(Exception): a.inspect(self.put(bad))
    def test_rejects_credentials_and_urls_in_content(self):
        for text in ("access_token=abc", "Bearer abc", "https://graph.facebook.com/x", "EAAB" + "x" * 20, "y" * 300):
            doc = self.doc(); doc["observations"][-1]["api_version"] = text
            with self.assertRaises(Exception): a.inspect(self.put(doc))
        # Valores permitidos no esquema nao sao confundidos com credencial
    def test_rejects_actual_secret_value(self):
        raw = (ROOT / "dados/contas.json").read_bytes()
        with self.assertRaises(Exception): a.inspect(self.put(raw=raw), secret="followers_count")
    def test_cli_error_has_no_content(self):
        d = self.put(extra="x.txt"); out = io.StringIO()
        r = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/account_observations.py"), "inspect", "--work", str(d), "--repo", str(ROOT)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1); self.assertNotIn(str(d), r.stdout + r.stderr)

REAL = json.loads((ROOT / "historico/data/catalogo.json").read_text(encoding="utf-8"))

def pasta_cat(doc=None, extra=None, raw=None):
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "catalogo.json").write_bytes(raw if raw is not None else json.dumps(REAL if doc is None else doc, ensure_ascii=False, indent=1, sort_keys=True).encode())
    if extra: (d / extra).write_text("x")
    return d
def rejeita(t, doc=None, **kw):
    with t.assertRaises(ValueError): c.validar(pasta_cat(doc, **kw), kw.get("atual"))

class CatalogoArtefato(unittest.TestCase):
    def test_accepts_real_catalog(self): self.assertEqual(c.main(["validar", str(pasta_cat())]), 0)
    def test_regression_minimal_documents_codex(self):
        for doc in ({"schema_version": 1}, {"schema_version": 1, "arquivos": False}, {}, [], {"schema_version": 1, **{k: None for k in c.CHAVES - {"schema_version"}}}):
            rejeita(self, doc)
            with contextlib.redirect_stderr(io.StringIO()): self.assertEqual(c.main(["validar", str(pasta_cat(doc))]), 1)
    def test_missing_each_required_field(self):
        for k in c.CHAVES:
            d = copy.deepcopy(REAL); d.pop(k); rejeita(self, d)
    def test_extra_key_wrong_version_and_zone(self):
        for mut in (lambda d: d.update(extra=1), lambda d: d.update(schema_version=2), lambda d: d.update(schema_version=True),
                    lambda d: d.update(fuso="UTC"), lambda d: d.update(gerado_em="ontem"), lambda d: d.update(fuso="https://x.y/z"),
                    lambda d: d.update(fuso="access_token=1")):
            d = copy.deepcopy(REAL); mut(d); rejeita(self, d)
    def test_incompatible_structures(self):
        muts = {
            "arquivos vazio": lambda d: d.update(arquivos=[]),
            "arquivos nao lista": lambda d: d.update(arquivos={}),
            "item nao objeto": lambda d: d["arquivos"].append("x"),
            "bytes negativo": lambda d: d["arquivos"][0].update(bytes=-1),
            "bytes bool": lambda d: d["arquivos"][0].update(bytes=True),
            "json_valido texto": lambda d: d["arquivos"][0].update(json_valido="sim"),
            "nome diferente": lambda d: d["arquivos"][0].update(nome="outro.json"),
            "caminho duplicado": lambda d: d["arquivos"].append(copy.deepcopy(d["arquivos"][0])),
            "caminho com ..": lambda d: d["arquivos"][0].update(caminho="../x.json", nome="x.json"),
            "chave removida": lambda d: d["arquivos"][0].pop("registros"),
            "precisao invalida": lambda d: d["arquivos"][0].update(precisao="ano"),
            "ausentes nao lista": lambda d: d.update(ausentes_esperados="x"),
            "ausentes com numero": lambda d: d.update(ausentes_esperados=[1]),
            "cobertura vazia": lambda d: d.update(cobertura={}),
            "cobertura sem linhas": lambda d: d["cobertura"].update(linhas=[]),
            "celula sem estado": lambda d: next(iter(d["cobertura"]["linhas"][0]["celulas"].values())).pop("estado"),
            "execucoes nao objeto": lambda d: d.update(execucoes=[]),
            "execucoes disponivel texto": lambda d: d["execucoes"].update(disponivel="true"),
            "execucoes disponivel sem workflows": lambda d: d["execucoes"].update(workflows={}),
            "execucoes disponivel sem obtido_em": lambda d: d["execucoes"].update(obtido_em=None),
            "execucoes workflow incompleto": lambda d: next(iter(d["execucoes"]["workflows"].values())).pop("cadencia"),
            "supabase tabela incompleta": lambda d: next(iter(d["supabase"]["tabelas"].values())).pop("linhas"),
            "supabase linhas texto": lambda d: next(iter(d["supabase"]["tabelas"].values())).update(linhas="1"),
            "url no conteudo": lambda d: d["arquivos"][0].update(campo_data="https://x.y/z"),
            "texto longo": lambda d: d["arquivos"][0].update(campo_data="y" * 500),
        }
        for nome, mut in muts.items():
            d = copy.deepcopy(REAL); mut(d)
            with self.subTest(nome): rejeita(self, d)
    def test_essential_files_required(self):
        for essencial in c.ESSENCIAIS:
            d = copy.deepcopy(REAL); d["arquivos"] = [a for a in d["arquivos"] if a["caminho"] != essencial]
            with self.subTest(essencial): rejeita(self, d)
    def test_truncated_catalog_and_json(self):
        raw = json.dumps(REAL, ensure_ascii=False, indent=1, sort_keys=True).encode()
        for n in (1, 40, len(raw) // 2, len(raw) - 3): rejeita(self, raw=raw[:n])
        rejeita(self, raw=b"")
        d = copy.deepcopy(REAL); d["arquivos"] = d["arquivos"][:len(d["arquivos"]) // 3] + [a for a in d["arquivos"] if a["caminho"] in c.ESSENCIAIS]
        d["arquivos"] = list({a["caminho"]: a for a in d["arquivos"]}.values())
        with self.assertRaises(ValueError): c.validar(pasta_cat(d), REAL)   # menos da metade dos arquivos do atual
    def test_extra_file_and_missing_dir(self):
        rejeita(self, extra="b.txt")
        with self.assertRaises(ValueError): c.validar(pathlib.Path(tempfile.mkdtemp()) / "nao")
    def test_legitimate_unavailable_sources_are_accepted_and_identified(self):
        for bloco, itens, motivos in (("execucoes", "workflows", ("sem_credencial_de_leitura", "api_indisponivel")),
                                      ("supabase", "tabelas", ("configuracao_ausente", "supabase_indisponivel"))):
            for motivo in motivos:
                d = copy.deepcopy(REAL)   # como o gerador: preserva o conteudo anterior e marca como indisponivel
                d[bloco].update(disponivel=False, motivo=motivo)
                with self.subTest(bloco + motivo):
                    self.assertEqual(c.validar(pasta_cat(d))[bloco]["motivo"], motivo)
                d2 = copy.deepcopy(d); d2[bloco].update(obtido_em=None, **{itens: {}})   # primeira geracao, sem anterior
                self.assertFalse(c.validar(pasta_cat(d2))[bloco]["disponivel"])
        for bloco in ("execucoes", "supabase"):   # indisponivel sem motivo, ou disponivel com motivo, e ambiguo: rejeita
            d = copy.deepcopy(REAL); d[bloco].update(disponivel=False); d[bloco].pop("motivo", None); rejeita(self, d)
            d = copy.deepcopy(REAL); d[bloco]["motivo"] = "api_indisponivel"; rejeita(self, d)
    def test_generator_output_is_accepted(self):
        import gerar_catalogo as g
        cfg = json.loads((ROOT / "historico/interface/status-config.json").read_text(encoding="utf-8"))
        cat = g.montar(cfg, supabase=("u", "k"), buscar_gh=lambda *x: (_ for _ in ()).throw(OSError("rede")), buscar_sb=lambda *x: (_ for _ in ()).throw(OSError("rede")), repo="o/r", token="t")
        self.assertEqual(cat["execucoes"]["motivo"], "api_indisponivel"); self.assertEqual(cat["supabase"]["motivo"], "supabase_indisponivel")
        self.assertEqual(c.validar(pasta_cat(cat))["execucoes"]["disponivel"], False)

import gerar_catalogo as gc

class CatalogoPublicacao(unittest.TestCase):
    """Corrida e inventario na publicacao do catalogo, contra um remoto bare local (sem rede)."""
    ARQ = {"dados/posts.json": {"atualizado": "2026-12-20", "facebook": [], "instagram": []},
           "dados/contas.json": {"schema_version": 1}, "dados/metricas.json": {"a": 1}, "dados/stories.json": {"runs": []},
           "historico/data/metricool-a.json": {"x": 1}, "historico/data/metricool-b.json": {"y": 2}, "historico/data/metricool-c.json": {"z": 3}}
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp()); bare = self.tmp / "r.git"; self.repo = self.tmp / "w"
        git(self.tmp, "init", "--bare", "-b", "main", str(bare)); git(self.tmp, "clone", "-q", str(bare), str(self.repo))
        git(self.repo, "config", "user.name", "t"); git(self.repo, "config", "user.email", "t@t")
        for rel, v in self.ARQ.items(): self.escrever(self.repo, rel, json.dumps(v))
        self.escrever(self.repo, c.ALVO, "{}"); self.commit(self.repo, "base"); self.bare = bare
        self.base = git(self.repo, "rev-parse", "HEAD")
        self.salvar(self.repo / c.ALVO, self.cat("2026-12-20T10:00:00Z")); self.commit(self.repo, "catalogo base")
        self.old = {k: os.environ.pop(k) for k in list(os.environ) if k == "GITHUB_TOKEN" or k.startswith("GIT_CONFIG")}
        c.ANTES_DO_PUSH = lambda: None
    def tearDown(self):
        os.environ.update(self.old); c.ANTES_DO_PUSH = lambda: None
    @staticmethod
    def escrever(repo, rel, texto):
        f = pathlib.Path(repo) / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(texto, encoding="utf-8")
    def commit(self, repo, msg):
        git(repo, "add", "-A"); git(repo, "commit", "-q", "-m", msg); git(repo, "push", "-q", "origin", "HEAD:main")
    def cat(self, gerado, extra=0, raiz=None):
        d = copy.deepcopy(REAL); d["gerado_em"] = gerado
        d["arquivos"] = gc.inventariar_arquivos(raiz or self.repo)   # inventario autentico do estado atual do clone
        d["ausentes_esperados"] = []
        if extra: d["supabase"]["tabelas"] = {k: dict(v, linhas=v["linhas"] + extra) for k, v in d["supabase"]["tabelas"].items()}
        return d
    @staticmethod
    def salvar(path, doc): pathlib.Path(path).write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    def artefato(self, doc): return pasta_cat(doc)
    def gerar(self, gerado="2026-12-20T13:00:00Z", extra=1):
        """Catalogo candidato gerado sobre o estado ATUAL da main local (self.base passa a ser esse commit)."""
        self.base = git(self.repo, "rev-parse", "HEAD"); return self.cat(gerado, extra)
    def remoto(self, nome=c.ALVO): return json.loads(git(self.bare, "show", "HEAD:" + nome))
    def avancar(self, nome, texto=None, msg="avanco", remover=False):
        clone = self.tmp / ("c%d" % len(list(self.tmp.iterdir()))); git(self.tmp, "clone", "-q", str(self.bare), str(clone))
        git(clone, "config", "user.name", "o"); git(clone, "config", "user.email", "o@o")
        if remover: (clone / nome).unlink()
        else: self.escrever(clone, nome, texto)
        self.commit(clone, msg)
    def cli(self, art, **env):
        saida = self.tmp / "gh_output"; saida.write_text("")
        e = {**os.environ, "GITHUB_OUTPUT": str(saida)}; e.update(env)
        r = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/catalogo_artefato.py"), "publicar", str(art), "--repo", str(self.repo), "--base", self.base],
                           capture_output=True, text=True, env=e)
        resultado = dict(l.split("=", 1) for l in saida.read_text().splitlines())
        return r, resultado

    # --- corrida e frescor ---
    def test_publishes_newer_catalog_touching_only_the_catalog(self):
        art = self.artefato(self.gerar())
        self.assertEqual(c.publicar(art, self.repo, self.base, espera=0), "publicado")
        self.assertEqual(git(self.bare, "diff", "--name-only", "HEAD~1", "HEAD").splitlines(), [c.ALVO])
        self.assertEqual(self.remoto()["gerado_em"], "2026-12-20T13:00:00Z")
    def test_stale_artifact_is_discarded_without_error_and_with_reason(self):
        art = self.artefato(self.gerar())
        novo = self.cat("2026-12-20T16:00:00Z", 2); self.salvar(self.tmp / "n.json", novo)
        self.avancar(c.ALVO, (self.tmp / "n.json").read_text(encoding="utf-8"), "catalogo mais recente")
        head = git(self.bare, "rev-parse", "HEAD")
        r, out = self.cli(art)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(out, {"resultado": "obsoleto"}); self.assertIn("artefato_obsoleto", r.stdout)
        self.assertEqual(git(self.bare, "rev-parse", "HEAD"), head); self.assertEqual(self.remoto()["gerado_em"], "2026-12-20T16:00:00Z")
    def test_identical_catalog_is_a_valid_run(self):
        head = git(self.bare, "rev-parse", "HEAD"); self.base = head
        art = self.artefato(json.loads((self.repo / c.ALVO).read_text(encoding="utf-8")))
        r, out = self.cli(art)
        self.assertEqual((r.returncode, out), (0, {"resultado": "inalterado"})); self.assertEqual(git(self.bare, "rev-parse", "HEAD"), head)
    def test_publication_reports_published_only_when_really_published(self):
        r, out = self.cli(self.artefato(self.gerar()))
        self.assertEqual((r.returncode, out), (0, {"resultado": "publicado"}))
    def test_push_race_is_retried_on_fresh_main(self):
        art = self.artefato(self.gerar()); estado = {"n": 0}
        def corrida():
            estado["n"] += 1
            if estado["n"] == 1: self.avancar("dados/outro.json", '{"corrida": 1}')
        c.ANTES_DO_PUSH = corrida
        self.assertEqual(c.publicar(art, self.repo, self.base, espera=0), "publicado"); self.assertEqual(estado["n"], 2)
        self.assertEqual(git(self.bare, "show", "HEAD:dados/outro.json"), '{"corrida": 1}')
    def test_push_race_with_newer_catalog_discards_artifact(self):
        art = self.artefato(self.gerar()); self.salvar(self.tmp / "n.json", self.cat("2026-12-20T16:00:00Z", 2))
        c.ANTES_DO_PUSH = lambda: (self.avancar(c.ALVO, (self.tmp / "n.json").read_text(encoding="utf-8")), setattr(c, "ANTES_DO_PUSH", lambda: None))
        with self.assertRaisesRegex(ValueError, "artefato_obsoleto"): c.publicar(art, self.repo, self.base, espera=0)
        self.assertEqual(self.remoto()["gerado_em"], "2026-12-20T16:00:00Z")

    # --- falhas precisam falhar o job ---
    def test_definitive_push_failure_fails_the_job(self):
        from unittest import mock
        art = self.artefato(self.gerar()); n = {"i": 0}
        def sempre(): n["i"] += 1; self.avancar("dados/rodada%d.json" % n["i"], "{}")
        c.ANTES_DO_PUSH = sempre; head = git(self.bare, "rev-parse", "HEAD")
        with mock.patch.object(c.time, "sleep", lambda *_: None), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(c.main(["publicar", str(art), "--repo", str(self.repo), "--base", self.base]), 1)
        self.assertEqual(n["i"], 4); self.assertNotEqual(self.remoto()["gerado_em"], "2026-12-20T13:00:00Z")
    def test_validation_failure_fails_the_job(self):
        r, out = self.cli(pasta_cat({"schema_version": 1, "arquivos": False}))
        self.assertEqual(r.returncode, 1); self.assertEqual(out, {}); self.assertIn("rejeitado", r.stderr)
    def test_truncated_artifact_fails_the_job(self):
        d = self.gerar(); d["arquivos"] = [a for a in d["arquivos"] if a["caminho"] in c.ESSENCIAIS]   # 4 de 7 arquivos (>50%): so o inventario pega
        r, out = self.cli(self.artefato(d)); self.assertEqual((r.returncode, out), (1, {})); self.assertIn("inventario_omitido", r.stderr)
        d["arquivos"] = d["arquivos"][:1] + [a for a in d["arquivos"] if a["caminho"] in c.ESSENCIAIS[:0]]
        r, out = self.cli(self.artefato(d)); self.assertEqual(r.returncode, 1)
        self.assertEqual(self.remoto()["gerado_em"], "2026-12-20T10:00:00Z")
    def test_workflow_step_propagates_python_failure(self):
        passo = [s for s in wf("catalogo.yml")["jobs"]["publicar"]["steps"] if s.get("id") == "publicar"][0]
        self.assertEqual(passo["shell"], "bash"); texto = passo["run"]
        self.assertNotIn("tee", texto); self.assertNotRegex(texto.replace("||", ""), r"\|"); self.assertIn("set -euo pipefail", texto)
        runner = self.tmp / "runner"; (runner / "catalogo").mkdir(parents=True); (runner / "catalogo/catalogo.json").write_text('{"schema_version": 1}')
        r = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", texto], cwd=ROOT, capture_output=True, text=True,
                           env={**os.environ, "RUNNER_TEMP": str(runner), "GITHUB_WORKSPACE": str(self.repo), "BASE": self.base})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
    def test_pages_check_runs_only_after_effective_publication(self):
        passos = wf("catalogo.yml")["jobs"]["publicar"]["steps"]
        pages = [s for s in passos if "verificar_publicacao" in s.get("run", "")][0]
        self.assertEqual(pages["if"], "steps.publicar.outputs.resultado == 'publicado'")
        self.assertTrue(pages["continue-on-error"])

    # --- inventario contra a main ---
    def test_omitting_an_existing_file_blocks_even_when_only_one_of_many(self):
        d = self.gerar(); d["arquivos"] = [a for a in d["arquivos"] if a["caminho"] != "historico/data/metricool-b.json"]
        self.assertGreater(len(d["arquivos"]), 0.5 * len(self.cat("x")["arquivos"]))   # o limite de 50% nao pegaria
        r, out = self.cli(self.artefato(d)); self.assertEqual((r.returncode, out), (1, {})); self.assertIn("inventario_omitido", r.stderr)
        self.assertEqual(self.remoto()["gerado_em"], "2026-12-20T10:00:00Z")
    def test_new_file_after_generation_is_tolerated_and_reported(self):
        d = self.gerar(); art = self.artefato(d)
        self.avancar("historico/data/metricool-d.json", '{"novo": 1}')
        r, out = self.cli(art); self.assertEqual((r.returncode, out), (0, {"resultado": "publicado"})); self.assertIn("novos_apos_geracao: historico/data/metricool-d.json", r.stdout)
    def test_same_size_content_change_after_generation_is_not_published_as_current(self):
        d = self.gerar(); art = self.artefato(d); head = git(self.bare, "rev-parse", "HEAD")
        antes = self.ARQ["dados/metricas.json"]; novo = json.dumps({"a": 2})
        self.assertEqual(len(json.dumps(antes)), len(novo))   # mesmo tamanho em bytes, conteudo diferente
        self.avancar("dados/metricas.json", novo, "mudanca de mesmo tamanho")
        r, out = self.cli(art)
        self.assertEqual((r.returncode, out), (0, {"resultado": "obsoleto"})); self.assertIn("evidencia_desatualizada", r.stdout)
        self.assertEqual(self.remoto()["gerado_em"], "2026-12-20T10:00:00Z")
        # a geracao seguinte (sobre a main atual) publica normalmente
        git(self.repo, "pull", "-q", "origin", "main")
        r, out = self.cli(self.artefato(self.gerar("2026-12-20T18:00:00Z", 2))); self.assertEqual((r.returncode, out), (0, {"resultado": "publicado"}))
    def test_content_change_with_different_size_is_also_discarded(self):
        art = self.artefato(self.gerar()); self.avancar("dados/posts.json", '{"atualizado": "2026-12-21", "facebook": [1], "instagram": []}')
        r, out = self.cli(art); self.assertEqual((r.returncode, out), (0, {"resultado": "obsoleto"}))
    def test_file_removed_after_generation_is_tolerated_and_not_permanent(self):
        d = self.gerar(); art = self.artefato(d)
        self.avancar("historico/data/metricool-c.json", remover=True, msg="remocao legitima")
        r, out = self.cli(art); self.assertEqual((r.returncode, out), (0, {"resultado": "publicado"})); self.assertIn("removidos_apos_geracao: historico/data/metricool-c.json", r.stdout)
        # a proxima geracao ja nao lista o arquivo e nao fica bloqueada
        self.base = git(self.bare, "rev-parse", "HEAD"); git(self.repo, "pull", "-q", "origin", "main")
        prox = self.cat("2026-12-20T18:00:00Z", 3); self.assertNotIn("historico/data/metricool-c.json", [a["caminho"] for a in prox["arquivos"]])
        r, out = self.cli(self.artefato(prox)); self.assertEqual((r.returncode, out), (0, {"resultado": "publicado"}))
    def test_file_removed_before_generation_never_blocks(self):
        git(self.repo, "rm", "-q", "historico/data/metricool-c.json"); self.commit(self.repo, "remove antes")
        r, out = self.cli(self.artefato(self.gerar())); self.assertEqual((r.returncode, out), (0, {"resultado": "publicado"}))
    def test_listing_a_file_that_never_existed_blocks(self):
        d = self.gerar(); d["arquivos"].append(dict(d["arquivos"][0], caminho="dados/fantasma.json", nome="fantasma.json"))
        r, out = self.cli(self.artefato(d)); self.assertEqual((r.returncode, out), (1, {})); self.assertIn("inventario_fantasma", r.stderr)
    def test_entry_diverging_from_the_real_file_blocks(self):
        for campo, valor in (("bytes", 1), ("json_valido", False)):
            d = self.gerar(); [a for a in d["arquivos"] if a["caminho"] == "dados/posts.json"][0][campo] = valor
            r, out = self.cli(self.artefato(d)); self.assertEqual(r.returncode, 1, campo); self.assertIn("inventario_divergente", r.stderr)
    def test_existing_but_invalid_file_is_reported_as_invalid_and_accepted(self):
        self.escrever(self.repo, "historico/data/metricool-c.json", '{"truncado": '); self.commit(self.repo, "arquivo invalido")
        d = self.gerar(); item = [a for a in d["arquivos"] if a["caminho"] == "historico/data/metricool-c.json"][0]
        self.assertFalse(item["json_valido"])
        r, out = self.cli(self.artefato(d)); self.assertEqual((r.returncode, out), (0, {"resultado": "publicado"}))
        item["json_valido"] = True   # esconder o problema: bloqueia
        r, out = self.cli(self.artefato(d)); self.assertEqual(r.returncode, 1); self.assertIn("inventario_divergente", r.stderr)
    def test_external_unavailability_is_accepted_independently_of_inventory(self):
        d = self.gerar(); d["execucoes"].update(disponivel=False, motivo="api_indisponivel"); d["supabase"].update(disponivel=False, motivo="supabase_indisponivel")
        r, out = self.cli(self.artefato(d)); self.assertEqual((r.returncode, out), (0, {"resultado": "publicado"}))
        self.assertEqual(self.remoto()["execucoes"]["motivo"], "api_indisponivel")
    def test_base_must_be_a_real_commit(self):
        art = self.artefato(self.gerar())
        for base in ("main", "0" * 40, ""):
            with self.assertRaises(ValueError): c.publicar(art, self.repo, base, espera=0)
    def test_artifact_is_public_safe(self):
        raw = (pasta_cat() / "catalogo.json").read_text(encoding="utf-8")
        for token in ("access_token", "Bearer", "apikey", "EAA", "ghp_", "http://", "https://"): self.assertNotIn(token, raw)

def git(cwd, *args, **kw): return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, **kw).stdout.strip()

class PublishIsolated(unittest.TestCase):
    """Publicacao real do publicador contra um remoto bare local (nenhuma rede, nenhuma chamada a Meta)."""
    def build(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); bare = tmp / "r.git"; repo = tmp / "w"
        git(tmp, "init", "--bare", "-b", "main", str(bare)); git(tmp, "clone", str(bare), str(repo))
        git(repo, "config", "user.name", "t"); git(repo, "config", "user.email", "t@t")
        full = json.loads((ROOT / "dados/contas.json").read_text(encoding="utf-8"))
        before = dict(full, observations=full["observations"][:3])
        (repo / "dados").mkdir(); (repo / "dados/contas.json").write_bytes(a.canonical(before) + b"\n")
        (repo / "outro.txt").write_text("1"); git(repo, "add", "-A"); git(repo, "commit", "-m", "base"); git(repo, "push", "origin", "HEAD:main")
        now = dt.datetime.now(a.BRT); obs = copy.deepcopy(full["observations"][-1])
        obs.update(date=now.date().isoformat(), captured_at=now.isoformat(),
                   requested_until=now.date().isoformat(), requested_since=(now.date() - dt.timedelta(days=1)).isoformat())
        for k in ("collection", "reference"): obs.pop(k, None)
        for r in obs["networks"].values(): r.pop("coverage", None); r["insights"] = {}
        cand = dict(before, observations=before["observations"] + [obs]); a.validate(cand)
        work = tmp / "work"; work.mkdir(); (work / "candidate.json").write_bytes(a.canonical(cand) + b"\n")
        return tmp, bare, repo, work, cand
    def run_cli(self, repo, work, **env):
        return subprocess.run([sys.executable, "-B", str(ROOT / "scripts/account_observations.py"), "publish", "--work", str(work), "--repo", str(repo)],
                              capture_output=True, text=True,
                              env={k: v for k, v in os.environ.items() if k != "GITHUB_TOKEN" and not k.startswith("GIT_CONFIG")})
    def test_publishes_only_contas_and_is_idempotent(self):
        tmp, bare, repo, work, cand = self.build()
        r = self.run_cli(repo, work); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(git(bare, "diff", "--name-only", "HEAD~1", "HEAD").splitlines(), ["dados/contas.json"])
        self.assertEqual(json.loads(git(bare, "show", "HEAD:dados/contas.json")), cand)
        self.assertEqual(git(bare, "log", "-1", "--format=%an"), "github-actions[bot]")
    def test_second_run_same_day_never_adds_second_observation(self):
        tmp, bare, repo, work, cand = self.build()
        self.assertEqual(self.run_cli(repo, work).returncode, 0)
        git(repo, "pull", "origin", "main")
        before = git(bare, "rev-parse", "HEAD")
        r = self.run_cli(repo, work)   # mesmo candidato: nada novo -> no-op
        self.assertEqual(r.returncode, 0); self.assertEqual(git(bare, "rev-parse", "HEAD"), before)
        self.assertEqual(len(json.loads(git(bare, "show", "HEAD:dados/contas.json"))["observations"]), 4)
    def test_no_candidate_is_noop(self):
        tmp, bare, repo, work, cand = self.build(); (work / "candidate.json").unlink(); head = git(bare, "rev-parse", "HEAD")
        r = self.run_cli(repo, work); self.assertEqual(r.returncode, 0); self.assertEqual(git(bare, "rev-parse", "HEAD"), head)
    def test_tampered_candidate_is_rejected_before_any_push(self):
        tmp, bare, repo, work, cand = self.build(); head = git(bare, "rev-parse", "HEAD")
        bad = copy.deepcopy(cand); bad["observations"][0]["networks"]["facebook"]["followers_count"] += 1   # reescreve historico
        (work / "candidate.json").write_bytes(a.canonical(bad) + b"\n")
        self.assertEqual(self.run_cli(repo, work).returncode, 1); self.assertEqual(git(bare, "rev-parse", "HEAD"), head)
        (work / "candidate.json").write_bytes(a.canonical(cand) + b"\n"); (work / "extra.txt").write_text("x")
        self.assertEqual(self.run_cli(repo, work).returncode, 1); self.assertEqual(git(bare, "rev-parse", "HEAD"), head)
    def test_old_date_candidate_is_rejected(self):
        tmp, bare, repo, work, cand = self.build(); head = git(bare, "rev-parse", "HEAD")
        old = copy.deepcopy(cand); old["observations"].pop(); (work / "candidate.json").write_bytes(a.canonical(old) + b"\n")
        self.assertEqual(self.run_cli(repo, work).returncode, 0)   # igual ao atual -> sem publicacao
        self.assertEqual(git(bare, "rev-parse", "HEAD"), head)

class LateRecoveryAndGrowth(PublishIsolated):
    """Recuperacao apos virada do dia e crescimento do historico (herda build() da classe mae; os testes dela rodam de novo, sem prejuizo)."""
    def publicar_em(self, repo, work, quando):
        from unittest import mock
        limpo = {k: v for k, v in os.environ.items() if k != "GITHUB_TOKEN" and not k.startswith("GIT_CONFIG")}
        with mock.patch.dict(os.environ, limpo, clear=True), mock.patch.object(a, "agora", lambda: quando), contextlib.redirect_stdout(io.StringIO()):
            a.publish(repo, work)
    def test_publication_retried_next_day_is_rejected_without_changes(self):
        tmp, bare, repo, work, cand = self.build(); head = git(bare, "rev-parse", "HEAD")
        d = dt.date.fromisoformat(cand["observations"][-1]["date"])
        amanha = dt.datetime.combine(d + dt.timedelta(days=1), dt.time(10, 47), tzinfo=a.BRT)
        with self.assertRaises(Exception) as e: self.publicar_em(repo, work, amanha)
        self.assertEqual(type(e.exception).__name__, "GuardError"); self.assertEqual(git(bare, "rev-parse", "HEAD"), head)
        # ainda no mesmo dia (23:59 BRT) a repeticao funciona
        self.publicar_em(repo, work, dt.datetime.combine(d, dt.time(23, 59), tzinfo=a.BRT))
        self.assertEqual(len(json.loads(git(bare, "show", "HEAD:dados/contas.json"))["observations"]), 4)
    def test_late_observation_cannot_be_inserted_after_a_newer_one(self):
        tmp, bare, repo, work, cand = self.build()
        d = dt.date.fromisoformat(cand["observations"][-1]["date"])
        # a coleta de D+1 ja foi publicada; a de D chega atrasada
        proximo = copy.deepcopy(cand["observations"][-1]); proximo.update(date=(d + dt.timedelta(days=1)).isoformat(), requested_until=(d + dt.timedelta(days=1)).isoformat(), requested_since=d.isoformat())
        proximo["captured_at"] = dt.datetime.combine(d + dt.timedelta(days=1), dt.time(10, 47), tzinfo=a.BRT).isoformat()
        main_doc = dict(cand, observations=cand["observations"][:3] + [proximo]); a.validate(main_doc)
        (repo / "dados/contas.json").write_bytes(a.canonical(main_doc) + b"\n"); git(repo, "commit", "-qam", "d+1"); git(repo, "push", "origin", "HEAD:main"); head = git(bare, "rev-parse", "HEAD")
        quando = dt.datetime.combine(d + dt.timedelta(days=1), dt.time(12, 0), tzinfo=a.BRT)
        with self.assertRaises(Exception): self.publicar_em(repo, work, quando)
        self.assertEqual(git(bare, "rev-parse", "HEAD"), head)
        obs = [o["date"] for o in json.loads(git(bare, "show", "HEAD:dados/contas.json"))["observations"]]
        self.assertEqual(obs, sorted(set(obs)))
    def test_growth_guard_and_projection(self):
        tmp, bare, repo, work, cand = self.build()
        base = (repo / "dados/contas.json").stat().st_size
        a.inspect(work, "", base)   # crescimento de uma observacao: ok
        with self.assertRaises(Exception): a.inspect(work, "", base - a.MAX_GROWTH_BYTES)   # salto maior que o permitido
        bigger = pathlib.Path(tempfile.mkdtemp()); (bigger / "candidate.json").write_bytes(b" " * (a.MAX_CANDIDATE_BYTES + 1))
        with self.assertRaises(Exception): a.inspect(bigger)
    def test_complete_observation_size_and_years_to_ceiling(self):
        import test_account_observations as t
        obs, _, _ = t.run()   # observacao completa simulada (14 metricas, cobertura, referencia)
        um = len(a.canonical(t.doc_with(obs))); dois = len(a.canonical(t.doc_with(obs, dict(obs, date="2026-12-21"))))
        por_obs = dois - um
        self.assertLess(por_obs, 4096)   # margem de ~2x sobre o simulado (~1,8 KB) para valores reais e motivos de erro
        self.assertGreater(a.MAX_CANDIDATE_BYTES / (2 * por_obs * 365.25), 1.5)   # teto atual dura > 1,5 ano mesmo com observacoes 2x maiores
        self.assertLess(por_obs * 3, a.MAX_GROWTH_BYTES)

if __name__ == "__main__": unittest.main()
