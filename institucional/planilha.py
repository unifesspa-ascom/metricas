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


INC, PAR, DEP = "Incorporada", "Incorporada parcialmente", "Depende de implementação"
COBERTURA_V21 = [
    (1, "Resumo executivo", INC, "Resumo", "Totais por fórmula sobre a aba Publicações."),
    (2, "Homologação institucional", INC, "Homologação, Retificações; inst_hom.*", "Versões preservadas; decisão de publicação separada."),
    (3, "Ocorrências institucionais", INC, "Ocorrências; inst_core.occurrence", "Visibilidade pública/administrativa obrigatória."),
    (4, "Disponibilidade das publicações", INC, "Publicações (colunas de disponibilidade); inst_core.availability_history", "1.008 desconhecidas permanecem desconhecidas; evidência obrigatória para mudar o estado."),
    (5, "Cobertura de comentários", PAR, "inst_core.publication.comments_state/comments_observed_at", "Campo no modelo e nos testes; coletor de produção não alterado (aguarda autorização)."),
    (6, "Fontes × arquivamento", DEP, "-", "Análise derivada; reconstruir sobre availability_history quando houver observações."),
    (7, "Recuperação de arquivados", PAR, "Documento V2.1 §recuperação", "Procedimento documental; não é dado do banco."),
    (8, "Consolidação 2025", INC, "Consolidação", "COUNTIFS sobre Publicações."),
    (9, "Consolidação 2026", INC, "Consolidação", "COUNTIFS sobre Publicações."),
    (10, "Comparação painel × base", DEP, "-", "Depende de integração com o painel atual (Entrega 2)."),
    (11, "Conciliação entre fontes", PAR, "Lotes de importação, Identificadores externos", "Equivalência de IDs e eventos de lote; comparação entre fontes por indicador pendente."),
    (12, "Divergências e pendências", PAR, "batch_event, inclusion_note, Qualidade e investigação", "Pendências textuais ficam nos relatórios."),
    (13, "Publicações FB", INC, "Publicações", "Rede = facebook."),
    (14, "Publicações IG", INC, "Publicações", "Rede = instagram."),
    (15, "Colaborações T4-2026", INC, "Publicações (autoria colaboração)", "Mesmo dia/formato não exclui; ver nota de conferência."),
    (16, "Inventário de colaborações", INC, "Publicações; inst_core.publication.collaborator", "-"),
    (17, "Diagnóstico colaborações T4", PAR, "Relatório de divergências", "Texto analítico, não tabela do banco."),
    (18, "Stories FB", DEP, "-", "Sem fonte estruturada importada nesta entrega."),
    (19, "Stories IG", INC, "Publicações (kind=story)", "Fuso dos stories da planilha histórica não convertido (não comprovado)."),
    (20, "Conciliação Stories IG", DEP, "-", "Conciliação de stories contra levantamento manual não implementada."),
    (21, "Conciliação manual", INC, "Conciliação manual", "Classes: identidade comprovada, métricas exatas, provável, ambígua, sem correspondência, insuficiente."),
    (22, "Comparação mensal manual", DEP, "-", "Agregação mensal derivada."),
    (23, "Pendências conferência manual", INC, "Conciliação manual (classes ambígua/sem correspondência)", "-"),
    (24, "Inventário sem registro manual", PAR, "Consulta sobre manual_match", "Reproduz 35 no IG T1/2026; aba dedicada pendente."),
    (25, "Diário FB", INC, "Diário (Insights)", "Valores informados; posições sem valor ficam indisponíveis."),
    (26, "Diário IG", INC, "Diário (Insights)", "-"),
    (27, "Histórico de seguidores", INC, "Diário (Insights)", "Fluxo diário informado pela plataforma, não estoque."),
    (28, "Interações calc × Insights", DEP, "-", "Cálculo derivado."),
    (29, "Reações FB — diagnóstico", DEP, "-", "Definição: soma das reações nativas; totais históricos divergentes sem homologação."),
    (30, "Proposta correção série FB", DEP, "-", "Deslocamento de 1 dia documentado; correção não aplicada ao bruto."),
    (31, "Dicionário de indicadores", PAR, "Hierarquia de fontes; metric_name", "Dicionário completo permanece documental."),
    (32, "Procedência dos dados", INC, "Lotes de importação", "SHA-256, fonte, período, data de importação."),
    (33, "Registro de validações", INC, "inst_core.audit_log; Homologação", "-"),
    (34, "Histórico de alterações", INC, "inst_core.audit_log; Retificações", "-"),
    (35, "Critérios de fechamento", INC, "inst_hom.period_closure", "Período fechado só aceita retificação."),
]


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


def generate(cur, path, variant="interna", generated_at=None, comparacao=None):
    if variant not in ("interna", "publica"):
        raise ValueError("variant deve ser 'interna' ou 'publica'")
    if variant == "publica":
        # Gera com o papel público (sem privilégios adicionais); restaura o papel ao final.
        cur.execute("select current_user, session_user")
        original, session = cur.fetchone()
        cur.execute("set role inst_publico")
        try:
            return _generate(cur, path, variant, generated_at, comparacao)
        finally:
            if original == session:
                cur.execute("reset role")
            else:
                cur.execute("select set_config('role', %s, false)", (original,))
    return _generate(cur, path, variant, generated_at, comparacao)


def _generate(cur, path, variant, generated_at, comparacao=None):
    wb = Workbook(); wb.remove(wb.active)
    wb.properties.creator = "Ascom/Unifesspa (geração automática)"; wb.properties.lastModifiedBy = None; wb.properties.title = "Base institucional de métricas"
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
        cur.execute("select perspective, indicator, level, source, criteria from inst_core.source_hierarchy order by perspective, indicator, level, source")
        _sheet(wb, "Hierarquia de fontes", "Hierarquia de fontes por indicador e perspectiva", ["Perspectiva", "Indicador", "Nível", "Fonte", "Critério"],
               [list(r) for r in cur.fetchall()], [24, 28, 8, 46, 90], sub="A: desempenho da conta no período · B: produção e desempenho dos conteúdos publicados no período. Fonte incompleta não elimina registros válidos de outras fontes.")
        cur.execute("""select p.network, p.external_id, i.source, i.raw_id, i.account_id, i.post_id from inst_core.external_identifier i join inst_core.publication p on p.id=i.publication_id
                       where i.entity_type not in ('link','component') and i.publication_id in (select publication_id from inst_core.external_identifier where entity_type not in ('link','component') group by 1 having count(distinct raw_id) > 1) order by p.network, p.external_id, i.raw_id""")
        _sheet(wb, "Identificadores externos", "Identificadores equivalentes preservados (mesma publicação, formatos distintos)", ["Rede", "ID institucional (texto)", "Fonte", "ID bruto (texto)", "Conta/página", "Publicação"],
               [list(r) for r in cur.fetchall()], [11, 24, 28, 34, 20, 24], text_cols=(2, 4, 5, 6), sub="IDs originais nunca são removidos; equivalência só entre prefixo da conta institucional e ID sem prefixo.")
        cur.execute("select availability, quality, count(*) from inst_core.measurement group by 1,2 order by 1,2")
        q_rows = [list(r) for r in cur.fetchall()]
        cur.execute("""select p.network, p.external_id, p.published_date_belem, m.metric, m.value, m.source from inst_core.measurement_under_investigation m join inst_core.publication p on p.id=m.publication_id order by 3""")
        inv = [["Zero em investigação", *map(str, r)] for r in cur.fetchall()]
        _sheet(wb, "Qualidade e investigação", "Qualidade das medições", ["Situação/qualidade", "Detalhe 1", "Detalhe 2", "Detalhe 3", "Detalhe 4", "Detalhe 5", "Detalhe 6"],
               [[f"{a} / {b}", n] for a, b, n in q_rows] + inv, [34, 14, 14, 14, 14, 14, 14],
               sub="Zero informado permanece zero; zero implausível fica sinalizado; ausência, erro de coleta e métrica não suportada são estados distintos.")
        _sheet(wb, "Cobertura V2.1", "Matriz de cobertura das 35 abas da V2.1", ["Nº", "Aba da V2.1", "Situação", "Onde está no novo sistema", "Observação"],
               [list(r) for r in COBERTURA_V21], [5, 36, 26, 56, 90])
        # --- metodologia (006)
        cur.execute("""select metric_key, version, institutional_name, platform_name, definition, network, measured_object, granularity, window_kind, aggregation_rule,
                       add_over_time, add_across_publications, add_across_networks, primary_origin, channel, collected_at, valid_from, valid_to, coverage, limitations, doc_reference
                       from inst_core.metric_definition order by measured_object, metric_key, version""")
        _sheet(wb, "Dicionário de indicadores", "Dicionário de indicadores (versionado)",
               ["Chave", "Versão", "Nome institucional", "Nome na plataforma", "Definição", "Rede", "Objeto medido", "Granularidade", "Janela", "Regra de agregação", "Soma no tempo?", "Soma entre publicações?",
                "Soma entre redes?", "Origem primária", "Ferramenta", "Consultada em", "Vigência desde", "Vigência até", "Cobertura", "Limitações", "Referência oficial"],
               [["sim" if v is True else "não" if v is False else v for v in r] for r in cur.fetchall()],
               [24, 8, 30, 28, 60, 10, 14, 14, 16, 20, 10, 12, 10, 10, 22, 12, 12, 12, 34, 60, 50],
               sub="Mudanças de definição criam nova versão; o histórico mantém a versão vigente na data da medição. Nenhuma métrica não aditiva é somada.")
        _sheet(wb, "Regras de agregação", "Regras de agregação (aplicadas no banco, na consolidação, na homologação e na exportação)", ["Dimensão", "Regra"],
               [["Tempo", "Somar dias/meses/trimestres só para métricas aditivas no tempo e com cobertura completa; alcance único, contas engajadas, estoques e taxas: valor oficial da janela ou n/d."],
                ["Publicações", "Somar publicações só quando a métrica é aditiva entre publicações; a soma do alcance das publicações NÃO é o alcance único da conta."],
                ["Redes", "Alcance, seguidores e estoques de Facebook e Instagram nunca formam público institucional único."],
                ["Fontes", "A mesma métrica de ferramentas diferentes nunca é somada; usa-se a fonte de maior nível (hierarquia)."],
                ["Snapshots", "Medições acumuladas da mesma publicação em datas diferentes nunca são somadas; vale a última válida."],
                ["Taxas", "Percentuais e razões não são somados nem tiram média de médias; recalcular a partir de numerador e denominador."],
                ["Ausência", "n/d não é zero; cobertura incompleta devolve n/d com o motivo."]], [16, 120])
        cur.execute("select source, primary_origin, channel, independence_group from inst_core.source_provenance order by source")
        _sheet(wb, "Procedência das fontes", "Origem primária × ferramenta de obtenção", ["Fonte registrada", "Origem primária", "Ferramenta/canal", "Grupo de independência"],
               [list(r) for r in cur.fetchall()], [26, 18, 30, 24],
               sub="Fontes do mesmo grupo (ex.: Metricool e Supermetrics reproduzindo a Meta) NÃO são confirmações independentes.")
        cur.execute("select metric_key, network, channel, granularity, window_description, availability, evidence, verified_at from inst_core.metric_availability order by metric_key, network, channel")
        _sheet(wb, "Disponibilidade dos indicadores", "Matriz de disponibilidade por indicador, rede, fonte, granularidade e janela",
               ["Indicador", "Rede", "Fonte", "Granularidade", "Janela", "Disponibilidade", "Evidência", "Verificada em"], [list(r) for r in cur.fetchall()],
               [26, 11, 22, 14, 18, 26, 80, 12], sub="Lacunas permanecem n/d; nenhuma estimativa foi usada.")
        from institucional import agregacao as _A
        cur.execute("select distinct p.network, m.metric from inst_core.measurement m join inst_core.publication p on p.id=m.publication_id where p.kind<>'story' order by 1,2")
        pares = cur.fetchall()
        cob = []
        for ano in (2025, 2026):
            for rede, metrica in pares:
                r = _A.publicacoes(cur, rede, metrica, dt.date(ano, 1, 1), dt.date(ano, 12, 31))
                cob.append([rede, ano, metrica, r["elegiveis"], r["com_medicao"], r["sem_medicao"], float(r["cobertura_pct"]) if r["cobertura_pct"] is not None else None,
                            float(r["valor"]) if r["valor"] is not None else None, r["status"], r["inventario"], r["motivo"] or "", r["ressalva"] or ""])
        _sheet(wb, "Cobertura das métricas", "Cobertura da medição por rede, ano e métrica (feed e reels)",
               ["Rede", "Ano", "Métrica", "Publicações elegíveis", "Com medição válida", "Sem medição válida", "Cobertura %", "Valor observado", "Situação", "Inventário", "Motivo", "Ressalva"],
               cob, [11, 7, 20, 12, 12, 12, 10, 14, 16, 14, 70, 50],
               sub="Valor observado só é total quando a situação é 'completo'. 'parcial' = soma apenas das publicações medidas (não é o total); 'n/d' não é zero. Cobertura da métrica é diferente da completude do inventário.")
        cur.execute("select metric_key, network, period_description, compared_with, comparable_days, matches_gained, matches_net, divergences, summary, verified_at from inst_core.definition_evidence order by metric_key, network, id")
        _sheet(wb, "Evidências de definição", "Evidências sobre a definição provisória da coluna 'Seguidores' (Insights)",
               ["Métrica", "Rede", "Período", "Comparada com", "Dias comparáveis", "Coincide com conquistados", "Coincide com saldo", "Divergências", "Resumo", "Verificada em"],
               [list(r) for r in cur.fetchall()], [28, 11, 26, 40, 11, 14, 12, 12, 70, 12],
               sub="Definição PROVISÓRIA: coincide com 'conquistados' nos dias comparados, mas não há documentação oficial que a confirme; não é somada nem homologada.")
        cur.execute("""select f.class, f.status, a.network, a.external_id, b.external_id, f.evidence from inst_core.duplicate_finding f
                       join inst_core.publication a on a.id=f.publication_a join inst_core.publication b on b.id=f.publication_b order by f.class, f.id""")
        pend = [["Duplicidade " + r[0], *r[1:]] for r in cur.fetchall()]
        cur.execute("""select 'Conciliação manual', x.class, m.period, m.sheet || ' linha ' || m.line, coalesce(p.external_id, ''), coalesce(x.note, '') from inst_core.manual_match x
                       join inst_core.manual_record m on m.id=x.manual_record_id left join inst_core.publication p on p.id=x.publication_id
                       where x.class in ('ambigua','sem_correspondencia','informacao_insuficiente') order by m.period, m.sheet, m.line""")
        pend += [list(r) for r in cur.fetchall()]
        _sheet(wb, "Pendências de conciliação", "Pendências de conciliação e duplicidade", ["Tipo", "Situação/classe", "Rede/período", "ID A / referência", "ID B / publicação", "Evidência"],
               pend, [28, 22, 14, 26, 26, 90], text_cols=(4, 5), sub="Possíveis duplicidades NÃO são unificadas; dependem de decisão humana.")
        if comparacao:
            _sheet(wb, "Comparação anterior", "Comparação com a versão anterior", ["Rede", "Formato", "Ano", "Trimestre", "Antes", "Depois", "Diferença"],
                   comparacao, [12, 12, 8, 10, 10, 10, 10], sub="Toda diferença é explicada e rastreável no relatório da migração.")
    # Ocorrências e homologação
    if publica:
        # Variante pública: SOMENTE as visões públicas autorizadas (inst_core.public_occurrence e inst_hom.public_indicator).
        # Nenhuma tabela interna é consultada; justificativas, aprovadores, evidências e demais campos internos não existem nessas visões.
        cur.execute("select title, category, start_date, end_date, dates_status, networks, indicators, description, confirmation from inst_core.public_occurrence order by start_date nulls last, title")
        rows = [[t, c, a, b, ds, ", ".join(nets or []), ", ".join(inds or []), d, conf] for t, c, a, b, ds, nets, inds, d, conf in cur.fetchall()]
        _sheet(wb, "Ocorrências", "Ocorrências institucionais (públicas)", ["Título", "Categoria", "Data inicial", "Data final", "Situação das datas", "Redes", "Indicadores potencialmente afetados", "Descrição", "Confirmação"],
               rows, [44, 24, 12, 12, 16, 22, 40, 70, 14], sub="Datas desconhecidas permanecem em branco. Ocorrências contextualizam os resultados; não alteram números.")
        cur.execute("select indicator, network, format, period_type, period_label, value, coverage, technical_status, version, published_at from inst_hom.public_indicator order by indicator, network, period_label")
        _sheet(wb, "Homologação", "Indicadores homologados e autorizados para publicação", ["Indicador", "Rede", "Formato", "Tipo de período", "Período", "Valor", "Cobertura", "Situação técnica", "Versão", "Publicado em"],
               [[a, b, c, d, e, float(f) if f is not None else None, g, h, i, j.replace(tzinfo=None) if j else None] for a, b, c, d, e, f, g, h, i, j in cur.fetchall()], [34, 11, 14, 12, 12, 12, 24, 16, 8, 18],
               sub="Somente indicadores homologados e com decisão explícita de publicação.")
    else:
        cur.execute("select title, category, start_date, end_date, dates_status, networks, indicators, description, evidence, confirmation, visibility from inst_core.occurrence order by start_date nulls last, id")
        rows = [[t, c, a, b, ds, ", ".join(nets or []), ", ".join(inds or []), d, e, conf, "Pública" if vis == "public" else "Administrativa"] for t, c, a, b, ds, nets, inds, d, e, conf, vis in cur.fetchall()]
        _sheet(wb, "Ocorrências", "Ocorrências institucionais", ["Título", "Categoria", "Data inicial", "Data final", "Situação das datas", "Redes", "Indicadores potencialmente afetados", "Descrição", "Evidência", "Confirmação", "Exibição"],
               rows, [44, 24, 12, 12, 16, 22, 40, 70, 40, 14, 14], sub="Datas desconhecidas permanecem em branco. Ocorrências contextualizam os resultados; não alteram números.")
        cur.execute("""select indicator, network, format, period_type, period_label, value, coverage, technical_status, institutional_status, source, justification, approved_by, approved_at, version
                       from inst_hom.homologation_current order by id""")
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
    from institucional import agregacao
    agregacao.verificar_exportacao(wb)
    wb.save(path)
    return path
