#!/usr/bin/env python3
"""Decide se uma regeneracao do catalogo, disparada por uma coleta de stories, deve virar commit.

Objetivo: o painel nao pode mostrar como atrasada uma coleta de stories bem-sucedida, mas tambem nao se deve gerar um
commit (e um build do Pages) a cada coleta horaria. Regra (somente para workflow_run de 'Observar stories do Instagram'):
  - falha, cancelamento ou ocorrencia nova, mudanca de estado do workflow ou recuperacao apos nao-sucesso: publica NA HORA;
  - qualquer mudanca em outras fontes: publica;
  - coleta bem-sucedida de rotina: publica no maximo a cada INTERVALO_H horas (a evidencia fica com no maximo esse atraso,
    bem abaixo do limite de 6 h do painel);
  - demais eventos (agenda do catalogo, push, outras coletas): comportamento anterior (publica se o gerador mudou o arquivo).
Nao coleta nada, nao grava dados; apenas reverte o arquivo local quando a decisao e coalescer."""
import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

WORKFLOW_STORIES = "Observar stories do Instagram"
ARQUIVO_STORIES = "update-stories.yml"
CAMINHO_INVENTARIO = "dados/stories.json"
INTERVALO_H = 2.0


def _instante(v):
    return dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))


def _mascarar(c):
    c = json.loads(json.dumps(c))
    c.pop("gerado_em", None)
    for b in ("execucoes", "supabase"):
        if isinstance(c.get(b), dict):
            c[b].pop("obtido_em", None)
    if isinstance(c.get("execucoes", {}).get("workflows"), dict):
        c["execucoes"]["workflows"].pop(ARQUIVO_STORIES, None)
    c["arquivos"] = [a for a in c.get("arquivos", []) if a.get("caminho") != CAMINHO_INVENTARIO]
    return c


def _wf(c):
    return (c.get("execucoes", {}).get("workflows") or {}).get(ARQUIVO_STORIES) or {}


def _conclusao(wf):
    return ((wf.get("ultima_conclusiva") or {}).get("conclusao"))


def decidir(antigo, novo, evento, workflow, conclusao, agora, intervalo_h=INTERVALO_H):
    """Devolve (publicar, motivo)."""
    if evento != "workflow_run" or workflow != WORKFLOW_STORIES:
        return True, "fora_da_regra"
    if not antigo or not novo:
        return True, "sem_catalogo_anterior"
    a, n = _wf(antigo), _wf(novo)
    if conclusao != "success":
        return True, "coleta_sem_sucesso"
    if _mascarar(antigo) != _mascarar(novo):
        return True, "outras_mudancas"
    if (a.get("estado") != n.get("estado")) or (a.get("ocorrencias") or []) != (n.get("ocorrencias") or []):
        return True, "estado_ou_ocorrencias_mudaram"
    if _conclusao(a) not in (None, "success") or _conclusao(n) != "success":
        return True, "recuperacao_ou_transicao"
    try:
        idade_h = (agora - _instante(antigo["gerado_em"])).total_seconds() / 3600
    except (KeyError, ValueError):
        return True, "idade_desconhecida"
    if idade_h >= intervalo_h:
        return True, f"evidencia_com_{idade_h:.1f}h"
    return False, f"coalescido_ha_{idade_h:.1f}h"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalogo", default="historico/data/catalogo.json")
    ap.add_argument("--evento", required=True)
    ap.add_argument("--workflow", default="")
    ap.add_argument("--conclusao", default="")
    ap.add_argument("--intervalo-horas", type=float, default=INTERVALO_H)
    a = ap.parse_args(argv)
    destino = Path(a.catalogo)
    try:
        novo = json.loads(destino.read_text(encoding="utf-8"))
        bruto = subprocess.run(["git", "show", f"HEAD:{a.catalogo}"], capture_output=True, text=True, check=True).stdout
        antigo = json.loads(bruto)
    except (OSError, ValueError, subprocess.CalledProcessError):
        print("decisao: publicar (sem catalogo anterior legivel)")
        return 0
    publicar, motivo = decidir(antigo, novo, a.evento, a.workflow, a.conclusao, dt.datetime.now(dt.timezone.utc), a.intervalo_horas)
    if publicar:
        print(f"decisao: publicar ({motivo})")
    else:
        subprocess.run(["git", "checkout", "--", a.catalogo], check=True)
        print(f"decisao: nao publicar ({motivo}); arquivo local revertido, sem commit nem build do Pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
