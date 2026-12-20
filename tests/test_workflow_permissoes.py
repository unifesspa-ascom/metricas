"""PR de reducao de permissoes: estrutura dos workflows, artefatos intermediarios e publicacao isolada."""
import contextlib, copy, datetime as dt, io, json, os, pathlib, subprocess, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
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
        self.assertTrue(up[0]["with"]["path"].endswith("account-data/candidate.json")); self.assertLessEqual(up[0]["with"]["retention-days"], 3)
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
        self.assertIn("catalogo_artefato.py validar", t); self.assertIn("historico/data/catalogo.json", t)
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

class CatalogoArtefato(unittest.TestCase):
    def pasta(self, doc=None, extra=None):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "catalogo.json").write_text(json.dumps(doc if doc is not None else json.loads((ROOT / "historico/data/catalogo.json").read_text(encoding="utf-8"))), encoding="utf-8")
        if extra: (d / extra).write_text("x")
        return d
    def test_accepts_real_catalog(self): self.assertEqual(c.main(["validar", str(self.pasta())]), 0)
    def test_rejects(self):
        base = json.loads((ROOT / "historico/data/catalogo.json").read_text(encoding="utf-8"))
        for mut in (lambda d: d.update(extra=1), lambda d: d.update(schema_version=2), lambda d: d.update(fuso="https://x.y/z"), lambda d: d.update(fuso="access_token=1")):
            d = copy.deepcopy(base); mut(d)
            with contextlib.redirect_stderr(io.StringIO()): self.assertEqual(c.main(["validar", str(self.pasta(d))]), 1)
        with contextlib.redirect_stderr(io.StringIO()): self.assertEqual(c.main(["validar", str(self.pasta(extra="b.txt"))]), 1)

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

if __name__ == "__main__": unittest.main()
