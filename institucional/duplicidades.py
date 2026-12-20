"""Duplicidade de publicações. Comprovada = identificador, shortcode ou link normalizado em comum (mesma rede, mesma família feed/reel).
Possível = só indício (mesmo instante de publicação); NUNCA unifica por legenda, horário, formato, colaborador ou métricas."""


def detect(cur):
    """Registra achados (idempotente). Retorna {'comprovada': n, 'possivel': n} de achados abertos/novos."""
    cur.execute("""
      insert into inst_core.duplicate_finding(publication_a, publication_b, class, evidence)
      select least(a.publication_id, b.publication_id), greatest(a.publication_id, b.publication_id), 'comprovada',
             'identificador em comum (' || a.entity_type || '/' || b.entity_type || '): ' || a.raw_id
      from inst_core.external_identifier a
      join inst_core.external_identifier b on a.network = b.network and a.raw_id = b.raw_id and a.publication_id < b.publication_id
      join inst_core.publication pa on pa.id = a.publication_id join inst_core.publication pb on pb.id = b.publication_id
      where (pa.kind = 'story') = (pb.kind = 'story')
      on conflict do nothing""")
    cur.execute("""
      insert into inst_core.duplicate_finding(publication_a, publication_b, class, evidence)
      select a.id, b.id, 'comprovada', 'shortcode em comum: ' || a.shortcode
      from inst_core.publication a join inst_core.publication b on a.network = b.network and a.shortcode = b.shortcode and a.id < b.id
      where a.shortcode is not null and (a.kind = 'story') = (b.kind = 'story')
      on conflict do nothing""")
    cur.execute("""
      insert into inst_core.duplicate_finding(publication_a, publication_b, class, evidence)
      select a.id, b.id, 'possivel', 'evidência fraca (horário isolado): mesmo instante de publicação (' || a.published_at_utc || ') sem identificador em comum; NÃO unificado'
      from inst_core.publication a join inst_core.publication b on a.network = b.network and a.published_at_utc = b.published_at_utc and a.id < b.id
      where a.kind <> 'story' and b.kind <> 'story' and a.time_basis = 'proven' and b.time_basis = 'proven'
        and not exists (select 1 from inst_core.duplicate_finding f where f.publication_a = a.id and f.publication_b = b.id and f.class = 'comprovada')
      on conflict do nothing""")
    cur.execute("select class, count(*) from inst_core.duplicate_finding where status <> 'descartada' group by 1")
    out = {"comprovada": 0, "possivel": 0}
    out.update({k: v for k, v in cur.fetchall()})
    return out


def apply_proven(cur):
    """Marca a duplicidade COMPROVADA (a publicação de menor id é a canônica). Possíveis permanecem abertas para decisão humana."""
    cur.execute("select publication_a, publication_b, evidence from inst_core.duplicate_finding where class='comprovada' and status='aberta' order by id")
    n = 0
    for a, b, ev in cur.fetchall():
        cur.execute("select inclusion_status from inst_core.publication where id=%s", (b,))
        if cur.fetchone()[0] == 'duplicate':
            continue
        cur.execute("select inst_core.mark_duplicate(%s,%s,%s)", (b, a, ev))
        n += 1
    return n


FRACA = "evidência fraca (horário isolado)"
SINAL = "sinal adicional:"


def registrar_sinal(cur, pub_a, pub_b, texto):
    """Registra outro indício além do horário (ex.: legenda e mídia idênticas conferidas por pessoa). Eleva a prioridade do grupo; nada é unificado."""
    a, b = sorted((pub_a, pub_b))
    cur.execute("""insert into inst_core.duplicate_finding(publication_a, publication_b, class, evidence) values (%s,%s,'possivel',%s)
                   on conflict (publication_a, publication_b, class) do update set evidence = inst_core.duplicate_finding.evidence || ' | ' || excluded.evidence""",
                (a, b, SINAL + " " + texto))


def agrupar(cur):
    """Agrupa suspeitas abertas relacionadas (componentes conexos): três publicações no mesmo minuto formam UM grupo, não três pendências.
    Prioridade: 'baixa' quando só há coincidência de horário; 'alta' quando há sinal adicional registrado. Horário isolado nunca é prioritário."""
    cur.execute("select id, publication_a, publication_b, evidence from inst_core.duplicate_finding where class='possivel' and status='aberta' order by id")
    pais = {}

    def raiz(x):
        pais.setdefault(x, x)
        while pais[x] != x:
            pais[x] = pais[pais[x]]
            x = pais[x]
        return x
    achados = cur.fetchall()
    for _, a, b, _ in achados:
        pais[raiz(a)] = raiz(b)
    grupos = {}
    for fid, a, b, ev in achados:
        g = grupos.setdefault(raiz(a), {"publicacoes": set(), "achados": [], "sinal_adicional": False})
        g["publicacoes"].update((a, b)); g["achados"].append(fid)
        if SINAL in ev:
            g["sinal_adicional"] = True
    saida = []
    for g in grupos.values():
        saida.append({"publicacoes": sorted(g["publicacoes"]), "achados": g["achados"], "prioridade": "alta" if g["sinal_adicional"] else "baixa"})
    return sorted(saida, key=lambda x: (x["prioridade"] != "alta", x["publicacoes"]))


def aplicar_decisoes(cur, decisoes, estrito=True):
    """Aplica decisões humanas já tomadas (ex.: 'falso_positivo') às suspeitas ABERTAS entre as publicações indicadas por (rede, ID original).
    Preserva a análise: o achado continua existindo, com a evidência original e a decisão anexada. Nunca altera inclusion_status nem medições.
    Exige papel com UPDATE em duplicate_finding (homologação/administração), não o importador. Retorna {'descartados': n, 'ausentes': [...]}."""
    descartados, ausentes = 0, []
    for d in decisoes:
        if d.get("decisao") != "falso_positivo":
            raise ValueError("Decisão não suportada: %r" % d.get("decisao"))
        ids = []
        for ext in d["ids"]:
            cur.execute("select id from inst_core.publication where network=%s and external_id=%s and kind <> 'story'", (d["rede"], ext))
            achadas = [r[0] for r in cur.fetchall()]
            if not achadas:
                ausentes.append((d["rede"], ext))
            ids += achadas
        for i, a in enumerate(sorted(ids)):
            for b in sorted(ids)[i + 1:]:
                cur.execute("""update inst_core.duplicate_finding set status='descartada',
                               evidence = evidence || ' | decisão institucional ' || %s || ' (' || %s || '): falso positivo — ' || %s
                               where publication_a=%s and publication_b=%s and class='possivel' and status='aberta'""",
                            (d["decidido_em"], d.get("decidido_por", "Ascom"), d["motivo"], a, b))
                descartados += cur.rowcount
    if estrito and ausentes:
        raise LookupError("Publicações não encontradas para a decisão: %s" % ausentes)
    return {"descartados": descartados, "ausentes": ausentes}
