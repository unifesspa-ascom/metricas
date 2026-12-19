"""Geração automática da planilha institucional a partir do banco (leitura apenas).

Variante 'interna' (completa, privada) e 'publica' (somente indicadores homologados e ocorrências públicas).
Totais por fórmulas (COUNTIFS) sobre a aba de publicações; IDs como texto; vazio ≠ zero.
"""
import datetime as dt

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L

GREEN = "1B5E20"
AUTHOR_PT = {"own_api": "Autoria própria (API)", "collab_unifesspa": "Colaboração iniciada pela Unifesspa",
             "collab_third_party": "Colaboração iniciada por terceiros e aceita", "unconfirmed": "Autoria não confirmada"}
AVAIL_PT = {"found_in_source": "Localizada na fonte na data da consulta", "archived": "Arquivada", "deleted": "Excluída",
            "collab_ended": "Colaboração encerrada", "unavailable_last_query": "Indisponível na última consulta", "unknown": "Situação desconhecida"}
INCL_PT = {"included": "Incluída", "under_review": "Em revisão", "excluded": "Excluída do inventário"}
COMMENTS_PT = {"enabled": "Habilitados", "disabled": "Desabilitados", "unavailable": "Informação indisponível", "unknown": "Desconhecida"}
KIND_PT = {"feed": "Feed/Reels", "reel": "Reel", "story": "Story"}


def _sheet(wb, name, title, cols, rows, widths, text_cols=(), sub=None):
    ws = wb.create_sheet(name[:31])
    ws["A1"] = title; ws["A1"].font = Font(bold=True, size=14, color=GREEN)
    if sub:
        ws["A2"] = sub; ws["A2"].font = Font(italic=True, color="555555")
    for i, c in enumerate(cols, 1):
        x = ws.cell(row=4, column=i, value=c); x.font = Font(bold=True, color="FFFFFF"); x.fill = PatternFill("solid", fgColor=GREEN); x.alignment = Alignment(wrap_text=True, vertical="center")
    for ri, r in enumerate(rows, 5):
        for ci, v in enumerate(r, 1):
            c = ws.cell(row=ri, column=ci, value=v)
            if ci in text_cols:
                c.number_format = "@"
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[L(i)].width = w
    ws.freeze_panes = "B5"
    if rows:
        ws.auto_filter.ref = f"A4:{L(len(cols))}{4 + len(rows)}"
    return ws


def generate(cur, path, variant="interna", generated_at=None):
    if variant not in ("interna", "publica"):
        raise ValueError("variant deve ser 'interna' ou 'publica'")
    wb = Workbook(); wb.remove(wb.active)
    now = (generated_at or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds")
    publica = variant == "publica"
    n_pub = 0
    if not publica:
        cur.execute("""select p.external_id, p.network, p.kind, p.published_at_original, p.origin_tz, p.published_date_belem, p.time_basis, p.permalink, p.authorship_class, p.collaborator,
                              p.inclusion_status, p.availability_state, p.availability_evidence, p.comments_state,
                              max(case when l.metric='views' then l.value end), max(case when l.metric='reach' then l.value end), max(case when l.metric='likes' then l.value end),
                              max(case when l.metric='comments' then l.value end), max(case when l.metric='shares' then l.value end), max(case when l.metric='saves' then l.value end)
                       from inst_core.publication p left join inst_core.last_valid_measurement l on l.publication_id=p.id
                       where p.published_date_belem >= '2025-01-01' or p.published_date_belem is null
                       group by p.id order by p.published_date_belem, p.external_id""")
        rows = []
        for i, r in enumerate(cur.fetchall(), 5):
            (ext, net, kind, orig, tz, dbel, basis, link, auth, collab, incl, av, ev, cm, vw, rc, lk, co, sh, sv) = r
            f = f'=IF(COUNT(Q{i}:T{i})=4,SUM(Q{i}:T{i}),"")' if net == "instagram" and kind == "feed" else None
            cov = ("Completa" if net == "instagram" and kind == "feed" and None not in (lk, co, sh, sv) else
                   "Parcial: componente indisponível" if net == "instagram" and kind == "feed" else "n/a")
            rows.append([ext, "Facebook" if net == "facebook" else "Instagram", KIND_PT[kind], orig.isoformat(sep=" ") if orig else None, tz, dbel, dbel.year if dbel else None,
                         ((dbel.month - 1) // 3 + 1) if dbel else None, link, AUTHOR_PT[auth], collab, INCL_PT[incl], AVAIL_PT[av], ev, COMMENTS_PT[cm],
                         basis, lk, co, sh, sv, vw, rc, f, cov])
        # colunas: A ID,B Rede,C Formato,D Data/hora original,E Fuso origem,F Data Belém,G Ano,H Trim,I Link,J Autoria,K Colaborador,L Inclusão,M Disponib.,N Evidência,O Comentários,P Base horária,Q Curtidas,R Coment.,S Compart.,T Salvos,U Views,V Alcance,W Interações(calc),X Cobertura
        _sheet(wb, "Publicações", "Publicações (inventário preservado)", ["ID (texto)", "Rede", "Formato", "Data/hora original", "Fuso de origem", "Data de publicação (Belém)", "Ano", "Trimestre", "Link",
               "Classificação de autoria", "Colaborador", "Inclusão no inventário", "Disponibilidade", "Evidência de disponibilidade", "Comentários", "Base do horário",
               "Curtidas", "Comentários (contador)", "Compartilhamentos", "Salvos", "Visualizações", "Alcance", "Interações calculadas (curtidas+comentários+compartilhamentos+salvos)", "Cobertura"],
               rows, [24, 10, 11, 18, 20, 14, 7, 9, 38, 36, 20, 14, 34, 44, 20, 12, 9, 12, 14, 8, 12, 10, 18, 26], text_cols=(1,),
               sub="Última medição válida por métrica; ausência não é zero. Interação calculada ≠ interação do Meta Insights. Somente Instagram feed tem cálculo.")
        n_pub = len(rows)
        # Consolidação por fórmulas
        ws = wb.create_sheet("Consolidação")
        ws["A1"] = "Consolidação (fórmulas sobre a aba Publicações; somente registros incluídos)"; ws["A1"].font = Font(bold=True, size=14, color=GREEN)
        heads = ["Rede", "Formato", "Ano", "Trimestre", "Inventário incluído", "Autoria própria (API)", "Colaborações aceitas", "Autoria não confirmada", "Em revisão (fora do total)", "Verificação"]
        for i, h in enumerate(heads, 1):
            c = ws.cell(row=3, column=i, value=h); c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor=GREEN)
        r = 4
        last = 4 + n_pub
        P = lambda col: f"Publicações!${col}$5:${col}${last}"
        for net in ("Facebook", "Instagram"):
            for fmt in ("Feed/Reels", "Story"):
                for y in (2025, 2026):
                    for q in (1, 2, 3, 4):
                        base = f'{P("B")},"{net}",{P("C")},"{fmt}",{P("G")},{y},{P("H")},{q}'
                        ws.cell(row=r, column=1, value=net); ws.cell(row=r, column=2, value=fmt); ws.cell(row=r, column=3, value=y); ws.cell(row=r, column=4, value=q)
                        ws.cell(row=r, column=5, value=f'=COUNTIFS({base},{P("L")},"Incluída")')
                        ws.cell(row=r, column=6, value=f'=COUNTIFS({base},{P("L")},"Incluída",{P("J")},"Autoria própria*")')
                        ws.cell(row=r, column=7, value=f'=COUNTIFS({base},{P("L")},"Incluída",{P("J")},"Colaboração*")')
                        ws.cell(row=r, column=8, value=f'=COUNTIFS({base},{P("L")},"Incluída",{P("J")},"Autoria não confirmada*")')
                        ws.cell(row=r, column=9, value=f'=COUNTIFS({base},{P("L")},"Em revisão")')
                        ws.cell(row=r, column=10, value=f'=IF(E{r}=F{r}+G{r}+H{r},"OK","ERRO")')
                        r += 1
        ws.cell(row=r + 1, column=1, value="Total").font = Font(bold=True)
        for col in "EFGHI":
            ws[f"{col}{r + 1}"] = f"=SUM({col}4:{col}{r - 1})"
        for i, w in enumerate([12, 12, 7, 10, 18, 18, 18, 20, 20, 12], 1):
            ws.column_dimensions[L(i)].width = w
        ws.freeze_panes = "A4"
        # Diário
        cur.execute("select network, activity_date, metric, value from inst_core.daily_activity_current where activity_date >= '2025-01-01' order by network, activity_date, metric")
        _sheet(wb, "Diário (Insights)", "Atividade diária do perfil (Meta Insights) — valores observados", ["Rede", "Data (competência)", "Métrica", "Valor"],
               [[("Facebook" if a == "facebook" else "Instagram"), b, c, float(d) if d is not None else None] for a, b, c, d in cur.fetchall()], [12, 16, 26, 14],
               sub="Série vigente: último valor válido por dia/métrica. Seguidores = fluxo diário informado pela plataforma (provisório), não estoque. Alcance/visualizadores diários não somam como público único.")
        cur.execute("select id, source, network, kind, file_name, file_sha256, period_start, period_end, status, imported_at from inst_raw.import_batch order by id")
        _sheet(wb, "Lotes de importação", "Lotes de importação (rastreabilidade)", ["Lote", "Fonte", "Rede", "Tipo", "Arquivo", "SHA-256", "Início", "Fim", "Situação", "Importado em"],
               [[a, b, c, d, e, f, g, h, i, j.replace(tzinfo=None) if j else None] for a, b, c, d, e, f, g, h, i, j in cur.fetchall()], [7, 22, 11, 14, 36, 66, 12, 12, 12, 20], text_cols=(6,))
        cur.execute("select event, count(*) from inst_raw.batch_event group by 1 order by 1")
        ev = cur.fetchall()
        cur.execute("""select m.period, m.sheet, m.line, m.record_date, m.record_date_corrected, m.reach, m.likes, m.comments, m.shares, m.tokens::text, x.class, p.external_id, x.cost
                       from inst_core.manual_record m left join inst_core.manual_match x on x.manual_record_id=m.id left join inst_core.publication p on p.id=x.publication_id order by m.period, m.sheet, m.line""")
        _sheet(wb, "Conciliação manual", "Levantamentos manuais × inventário", ["Período", "Aba", "Linha", "Data", "Data (corrigida)", "Alcance", "Curtidas", "Comentários", "Compartilhamentos", "Símbolos de indisponível", "Classificação", "ID associado (texto)", "Distância"],
               [list(r) for r in cur.fetchall()], [10, 11, 7, 12, 14, 10, 9, 11, 14, 22, 24, 22, 10], text_cols=(12,), sub="Aproximação não é identificação comprovada.")
        cur.execute("select publication_id, state, changed_at, reason, evidence from inst_core.availability_history order by id desc limit 5000")
        # (histórico de disponibilidade não é exportado em massa nesta versão; vide banco)
    # Ocorrências
    cur.execute(f"select title, category, start_date, end_date, dates_status, networks, indicators, description, evidence, confirmation, visibility from inst_core.occurrence {'where visibility=%s and confirmation in (%s,%s)' if publica else ''} order by start_date nulls last, id",
                ("public", "confirmed", "documented") if publica else None)
    cols = ["Título", "Categoria", "Data inicial", "Data final", "Situação das datas", "Redes", "Indicadores potencialmente afetados", "Descrição", "Evidência", "Confirmação", "Exibição"]
    rows = []
    for t, c, a, b, ds, nets, inds, d, e, conf, vis in cur.fetchall():
        rows.append([t, c, a, b, ds, ", ".join(nets or []), ", ".join(inds or []), d, e if not publica else None, conf, "Pública" if vis == "public" else "Administrativa"])
    if publica:
        cols = [c for c in cols if c != "Evidência"]; rows = [[v for i, v in enumerate(r) if i != 8] for r in rows]
    _sheet(wb, "Ocorrências", "Ocorrências institucionais" + (" (públicas)" if publica else ""), cols, rows, [44, 24, 12, 12, 16, 22, 40, 70, 40, 14, 14],
           sub="Datas desconhecidas permanecem em branco. Ocorrências contextualizam os resultados; não alteram números.")
    # Homologação
    cur.execute(f"""select indicator, network, format, period_type, period_label, value, coverage, technical_status, institutional_status, source, justification, approved_by, approved_at, version
                    from inst_hom.homologation_current {"where institutional_status='homologated'" if publica else ""} order by id""")
    _sheet(wb, "Homologação", "Homologação institucional", ["Indicador", "Rede", "Formato", "Tipo de período", "Período", "Valor", "Cobertura", "Situação técnica", "Situação institucional", "Fonte", "Justificativa", "Aprovado por", "Aprovado em", "Versão"],
           [[a, b, c, d, e, float(f) if f is not None else None, g, h, i, j, k, l, m.replace(tzinfo=None) if m else None, n] for a, b, c, d, e, f, g, h, i, j, k, l, m, n in cur.fetchall()],
           [34, 11, 14, 12, 12, 12, 24, 16, 18, 26, 50, 30, 18, 8])
    if not publica:
        cur.execute("select r.old_id, r.new_id, r.reason, r.requested_by, r.approved_by, r.at from inst_hom.rectification r order by r.id")
        _sheet(wb, "Retificações", "Histórico de retificações", ["Registro anterior", "Novo registro", "Justificativa", "Solicitado por", "Aprovado por", "Em"],
               [[a, b, c, d, e, f.replace(tzinfo=None)] for a, b, c, d, e, f in cur.fetchall()], [14, 14, 60, 20, 20, 20])
    # Resumo
    ws = wb.create_sheet("Resumo", 0)
    ws["A1"] = "Base institucional de métricas — Ascom/Unifesspa"; ws["A1"].font = Font(bold=True, size=16, color=GREEN)
    ws["A2"] = f"Gerada automaticamente em {now} · variante {variant} · fuso institucional America/Belem"
    ws["A4"] = "Leitura: valores observados e preservados; ausência ≠ zero; classificação de autoria e disponibilidade conforme evidência; validação técnica ≠ aprovação institucional."
    if not publica:
        ws["A6"] = "Publicações no inventário (2025–2026)"; ws["B6"] = f"=COUNTA(Publicações!A5:A{4 + n_pub})"
        ws["A7"] = "Incluídas"; ws["B7"] = f'=COUNTIF(Publicações!L5:L{4 + n_pub},"Incluída")'
        ws["A8"] = "Em revisão (fora dos totais)"; ws["B8"] = f'=COUNTIF(Publicações!L5:L{4 + n_pub},"Em revisão")'
        ws["A9"] = "Situação de disponibilidade desconhecida"; ws["B9"] = f'=COUNTIF(Publicações!M5:M{4 + n_pub},"Situação desconhecida")'
        ws["A11"] = "Eventos de importação"; ws["A11"].font = Font(bold=True)
        for i, (e, n) in enumerate(ev, 12):
            ws.cell(row=i, column=1, value=e); ws.cell(row=i, column=2, value=n)
    ws.column_dimensions["A"].width = 60; ws.column_dimensions["B"].width = 18
    wb.save(path)
    return path
