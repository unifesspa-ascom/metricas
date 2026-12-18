#!/usr/bin/env python3
"""Proteções do workflow backfill.yml (sem rede, sem credenciais).

plan     valida as entradas do workflow (variáveis INPUT_*) e grava o plano de execução;
run      executa scripts/backfill_metrics.py conforme o plano, sem shell;
compare  recusa remoções e sobrescritas fora da janela solicitada em dados/metricas.json.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODES = {"conteudo", "series", "ambos"}
MAX_YEARS = 5
MAX_DAYS = 731
FIRST_EDITABLE_QUARTER = (2026, 4)  # o histórico consolidado anterior nunca é reescrito


class GuardError(Exception):
    pass


def _bool(value, name):
    value = (value or "false").strip().lower()
    if value not in ("true", "false"):
        raise GuardError(f"{name} deve ser true ou false")
    return value == "true"


def _date(value, name):
    try:
        parsed = dt.date.fromisoformat(value)
    except ValueError:
        raise GuardError(f"{name} deve estar no formato AAAA-MM-DD") from None
    if parsed.isoformat() != value:
        raise GuardError(f"{name} deve estar no formato AAAA-MM-DD")
    return parsed


def _year(value, name):
    if not (value or "").isdigit() or len(value) != 4 or not 2000 <= int(value) <= 2100:
        raise GuardError(f"{name} deve ser um ano de 4 dígitos entre 2000 e 2100")
    return int(value)


def build_plan(inputs, today=None):
    """Valida as entradas e devolve {runs, windows, warnings}. Não há interpolação em shell."""
    today = today or dt.date.today()
    mode = (inputs.get("mode") or "series").strip()
    if mode not in MODES:
        raise GuardError("mode inválido")
    if mode == "conteudo":
        raise GuardError("O modo 'conteudo' não é suportado por scripts/backfill_metrics.py; "
                         "use o workflow backfill-posts.yml para publicações.")
    warnings = []
    flags = []
    if _bool(inputs.get("skip_instagram"), "skip_instagram"):
        flags.append("--skip-instagram")
    if _bool(inputs.get("dry_run"), "dry_run"):
        flags.append("--dry-run")
    _bool(inputs.get("only_pub_stories"), "only_pub_stories")  # aceito; scripts/backfill_metrics.py sempre coleta ambos
    if _bool(inputs.get("skip_engagement"), "skip_engagement"):
        warnings.append("skip_engagement não é suportado pelo script e foi ignorado.")
    start, end = (inputs.get("start_date") or "").strip(), (inputs.get("end_date") or "").strip()
    runs, windows = [], []
    if start or end:
        if not (start and end):
            raise GuardError("start_date e end_date devem ser informadas juntas")
        first, last = _date(start, "start_date"), _date(end, "end_date")
        if first > last:
            raise GuardError("start_date deve ser anterior ou igual a end_date")
        if last > today:
            raise GuardError("end_date não pode estar no futuro")
        if (last - first).days + 1 > MAX_DAYS:
            raise GuardError(f"O intervalo não pode exceder {MAX_DAYS} dias")
        runs.append(["--start", start, "--end", end, *flags])
        windows.append([start, end])
    else:
        first = _year(inputs.get("start_year") or "", "start_year")
        last = _year(inputs.get("end_year") or "", "end_year")
        if first > last or last - first + 1 > MAX_YEARS:
            raise GuardError(f"Intervalo de anos inválido (máximo {MAX_YEARS} anos)")
        if last > today.year:
            raise GuardError("end_year não pode estar no futuro")
        for year in range(first, last + 1):
            runs.append(["--year", str(year), *flags])
            windows.append([f"{year}-01-01", f"{year}-12-31"])
    return {"runs": runs, "windows": windows, "warnings": warnings, "dry_run": "--dry-run" in flags}


def _quarter(day):
    return int(day[:4]), (int(day[5:7]) - 1) // 3 + 1


def compare(old, new, windows):
    """Devolve (violações, atualizações). Dado removido ou alterado fora da janela é violação."""
    problems, updated = [], 0
    for doc, label in ((old, "anterior"), (new, "novo")):
        if not isinstance(doc, dict) or not isinstance(doc.get("series"), dict):
            raise GuardError(f"metricas.json {label} com estrutura inválida")

    def inside(day):
        return any(a <= day <= b for a, b in windows)

    for network, metrics in old["series"].items():
        for metric, days in (metrics or {}).items():
            fresh = ((new["series"].get(network) or {}).get(metric))
            if not isinstance(days, dict):
                continue
            if not isinstance(fresh, dict):
                problems.append(f"série removida: {network}/{metric}")
                continue
            for day, value in days.items():
                if day not in fresh:
                    problems.append(f"dia removido: {network}/{metric}/{day}")
                elif fresh[day] != value:
                    if inside(day):
                        updated += 1
                    else:
                        problems.append(f"valor alterado fora da janela: {network}/{metric}/{day}")
    for year, networks in (old.get("conteudo") or {}).items():
        for network, rows in (networks or {}).items():
            if not isinstance(rows, list):
                continue
            fresh = (((new.get("conteudo") or {}).get(year) or {}).get(network))
            if not isinstance(fresh, list):
                problems.append(f"conteúdo removido: {year}/{network}")
                continue
            for index, row in enumerate(rows):
                if row is None:
                    continue
                if index >= len(fresh) or fresh[index] is None:
                    problems.append(f"trimestre removido: {year}/{network}/{index + 1}")
                elif fresh[index] != row and (int(year), index + 1) < FIRST_EDITABLE_QUARTER:
                    problems.append(f"trimestre consolidado alterado: {year}/{network}/{index + 1}")
    return problems, updated


def _write_output(text):
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    plan_cmd = sub.add_parser("plan")
    plan_cmd.add_argument("--out", required=True)
    run_cmd = sub.add_parser("run")
    run_cmd.add_argument("--plan", required=True)
    cmp_cmd = sub.add_parser("compare")
    cmp_cmd.add_argument("--old", required=True)
    cmp_cmd.add_argument("--new", required=True)
    cmp_cmd.add_argument("--plan", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            inputs = {k[6:].lower(): v for k, v in os.environ.items() if k.startswith("INPUT_")}
            plan = build_plan(inputs)
            pathlib.Path(args.out).write_text(json.dumps(plan), encoding="utf-8")
            for warning in plan["warnings"]:
                print(f"::warning::{warning}")
            print(f"Plano validado: {len(plan['runs'])} execução(ões); dry_run={plan['dry_run']}.")
        elif args.command == "run":
            plan = json.loads(pathlib.Path(args.plan).read_text(encoding="utf-8"))
            for run in plan["runs"]:
                code = subprocess.run([sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/backfill_metrics.py"), *run],
                                      cwd=ROOT).returncode
                if code:
                    raise GuardError(f"backfill_metrics.py terminou com código {code}")
        else:
            plan = json.loads(pathlib.Path(args.plan).read_text(encoding="utf-8"))
            old = json.loads(pathlib.Path(args.old).read_text(encoding="utf-8"))
            new = json.loads(pathlib.Path(args.new).read_text(encoding="utf-8"))
            problems, updated = compare(old, new, plan["windows"])
            _write_output(f"### Backfill\nValores atualizados dentro da janela: **{updated}**. Violações: **{len(problems)}**.")
            if problems:
                for item in problems[:50]:
                    print(f"::error::{item}")
                raise GuardError(f"{len(problems)} violação(ões) de preservação; nada foi publicado")
            print(f"Preservação confirmada; {updated} valor(es) atualizado(s) dentro da janela.")
    except GuardError as error:
        print(f"::error::{error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
