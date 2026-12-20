"""Entrega 2: exportação do que é PÚBLICO na base institucional para o painel (arquivo estático).

Lê SOMENTE `inst_hom.public_indicator` (indicador homologado E com decisão explícita de publicação). Nada de camada bruta,
medições, identificadores externos ou dados pessoais. Sem escrita no banco. O arquivo gerado só entra no repositório público
com autorização expressa; por padrão o painel não o consulta (ver `historico/interface/institucional.js`).
"""
import datetime as dt
import json

SCHEMA = 1
CAMPOS = ("indicador", "rede", "formato", "tipo_periodo", "periodo", "valor", "cobertura", "situacao_tecnica", "versao", "publicado_em")
_PERMITIDOS = frozenset(CAMPOS)


def exportar_publico(cur, gerado_em=None):
    cur.execute("""select indicator, network, format, period_type, period_label, value, coverage, technical_status, version, published_at
                   from inst_hom.public_indicator
                   order by network nulls first, indicator, format nulls first, period_type, period_label, version""")
    itens = []
    for ind, rede, fmt, pt, pl, v, cob, ts, ver, pub in cur.fetchall():
        itens.append({"indicador": ind, "rede": rede, "formato": fmt, "tipo_periodo": pt, "periodo": pl,
                      "valor": None if v is None else float(v), "cobertura": cob, "situacao_tecnica": ts, "versao": ver,
                      "publicado_em": pub.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if pub else None})
    gerado = (gerado_em or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"schema_version": SCHEMA, "fonte": "inst_hom.public_indicator", "gerado_em": gerado, "indicadores": itens,
            "aviso": "Somente indicadores homologados e com publicação decidida. Ausência de um indicador não significa zero."}


def validar(doc):
    """Recusa campos fora da lista permitida e valores não numéricos; devolve o documento."""
    if doc.get("schema_version") != SCHEMA:
        raise ValueError("schema_version inesperado")
    for i in doc["indicadores"]:
        extra = set(i) - _PERMITIDOS
        if extra:
            raise ValueError(f"Campo não permitido no arquivo público: {sorted(extra)}")
        if i["valor"] is not None and not isinstance(i["valor"], (int, float)):
            raise ValueError("valor não numérico")
    return doc


def serializar(doc):
    return json.dumps(validar(doc), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
