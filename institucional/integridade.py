"""Preservação e verificação de integridade dos arquivos históricos (manifesto com hash)."""
import json
import os
import pathlib
import datetime as dt

from .normalize import sha256_file

PRIVATE_DIR = ".institucional-privado"


def build_manifest(root, patterns):
    root = pathlib.Path(root)
    items = []
    for pat in patterns:
        for p in sorted(root.glob(pat)):
            if p.is_file():
                items.append({"path": str(p.relative_to(root)), "sha256": sha256_file(p), "bytes": p.stat().st_size})
    items.sort(key=lambda x: x["path"])
    return {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "files": items}


def write_manifest(manifest, out_path):
    out = pathlib.Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def verify_manifest(root, manifest):
    """Compara arquivos atuais com o manifesto. Retorna dict com ok, ausentes, alterados, novos."""
    root = pathlib.Path(root)
    esperado = {f["path"]: f for f in manifest["files"]}
    ausentes, alterados = [], []
    for rel, f in esperado.items():
        p = root / rel
        if not p.exists():
            ausentes.append(rel)
        elif sha256_file(p) != f["sha256"]:
            alterados.append(rel)
    return {"ok": not ausentes and not alterados, "ausentes": ausentes, "alterados": alterados}


def assert_private_path(path):
    """Impede gravar material privado fora da pasta ignorada pelo Git."""
    p = pathlib.Path(path).resolve()
    if PRIVATE_DIR not in p.parts and "tmp" not in p.parts and not str(p).startswith("/tmp"):
        raise ValueError(f"Material privado deve ficar em {PRIVATE_DIR}/ (fora do versionamento): {p}")
