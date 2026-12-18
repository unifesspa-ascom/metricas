#!/usr/bin/env python3
"""Decide se uma regeneracao do catalogo, disparada por uma coleta de stories, deve virar commit.

Objetivo: o painel nao pode mostrar como atrasada uma coleta de stories bem-sucedida, mas tambem nao se deve gerar um
commit (e um build do Pages) a cada coleta horaria. Regra (somente para workflow_run de 'Observar stories do Instagram'):
  - falha, cancelamento ou ocorrencia nova, mudanca de estado do workflow ou recuperacao apos nao-sucesso: publica NA HORA;
  - resultado efetivo da coleta registrado em dados/stories.json (status, listing_status, pagination_status, insights_status):
    qualquer coleta nao saudavel (parcial, com falha) ou qualquer mudanca nesses campos, e qualquer mudanca de integridade
    do arquivo (json_valido/estrutura), publica NA HORA, mesmo com o workflow em 'success';
  - qualquer mudanca em outras fontes: publica;
  - coleta bem-sucedida, saudavel e sem mudanca relevante de estado: publica no maximo a cada INTERVALO_H horas (a evidencia fica com no maximo esse atraso,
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
    for a in c.get("arquivos", []):
        if a.get("caminho") == CAMINHO_INVENTARIO:     # so os campos que mudam a cada coleta saudavel; coleta/integridade ficam
            for k in CAMPOS_VOLATEIS_ARQUIVO:
                a.pop(k, None)
    return c


CAMPOS_VOLATEIS_ARQUIVO = ("bytes", "registros", "coletado_em", "por_periodo")
CAMPOS_COLETA = ("status", "listing_status", "pagination_status", "insights_status")
SAUDAVEL = {"status": "complete", "listing_status": "complete", "pagination_status": "exhausted", "insights_status": "complete"}


def _arquivo(c):
    return next((a for a in c.get("arquivos", []) if a.get("caminho") == CAMINHO_INVENTARIO), None)


def _coleta_saudavel(a):
    """Integridade do arquivo e resultado efetivo da ultima coleta. Campo ausente nao e problema; valor diferente do esperado e."""
    if not a or a.get("json_valido") is not True or (a.get("estrutura") or {}).get("valida") is False:
        return False
    coleta = a.get("coleta") or {}
    return all(coleta[k] == SAUDAVEL[k] for k in CAMPOS_COLETA if k in coleta)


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
    an, nn = _arquivo(antigo), _arquivo(novo)
    if not _coleta_saudavel(nn):
        return True, "coleta_nao_saudavel_ou_arquivo_com_problema"
    if (an or {}).get("coleta") != (nn or {}).get("coleta"):
        return True, "resultado_da_coleta_mudou"
    if (an or {}).get("json_valido") != (nn or {}).get("json_valido") or (an or {}).get("estrutura") != (nn or {}).get("estrutura"):
        return True, "integridade_do_arquivo_mudou"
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
