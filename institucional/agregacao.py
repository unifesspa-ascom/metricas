"""Consolidação segura: único caminho Python para somas. Delega às funções do banco e verifica exportações."""
import re

_NON_ADD_WORDS = ("alcance", "visualizadores", "seguidores", "taxa", "engajamento", "contas engajadas", "estoque", "%")


class AgregacaoIndevida(Exception):
    pass


def conta(cur, rede, metrica, d1, d2):
    cur.execute("select * from inst_core.consolidate_account(%s,%s,%s,%s)", (rede, metrica, d1, d2))
    v, st, motivo, metodo = cur.fetchone()
    return {"valor": v, "status": st, "motivo": motivo, "metodo": metodo}


def publicacoes(cur, rede, metrica, d1, d2):
    cur.execute("select * from inst_core.consolidate_publications(%s,%s,%s,%s)", (rede, metrica, d1, d2))
    v, st, motivo, n = cur.fetchone()
    return {"valor": v, "status": st, "motivo": motivo, "publicacoes": n}


def redes(cur, metrica, d1, d2):
    cur.execute("select * from inst_core.consolidate_networks(%s,%s,%s)", (metrica, d1, d2))
    v, st, motivo = cur.fetchone()
    return {"valor": v, "status": st, "motivo": motivo}


def verificar_exportacao(wb):
    """Recusa fórmulas SUM/AVERAGE sobre colunas cujo cabeçalho indica métrica não aditiva (alcance, seguidores, taxas...)."""
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if not (isinstance(c.value, str) and c.value.startswith("=")):
                    continue
                f = c.value.upper()
                if not re.search(r"\b(SUM|AVERAGE|SUMIF|SUMIFS|SUMPRODUCT|AVERAGEIF|AVERAGEIFS)\(", f):
                    continue
                for col in set(re.findall(r"\$?([A-Z]{1,2})\$?\d+", f)):
                    head = " ".join(str(ws[f"{col}{r}"].value or "") for r in range(1, 6)).lower()
                    hit = [w for w in _NON_ADD_WORDS if w in head]
                    if hit and not ("interações calculadas" in head):
                        raise AgregacaoIndevida(f"{ws.title}!{c.coordinate}: fórmula soma/média de coluna não aditiva ({hit[0]})")
    return True
