"""Calendário de ocorrências institucionais. Datas não confirmadas ficam NULAS (nunca inventadas)."""

SEED = [
    # título, categoria, início, fim, status das datas, redes, indicadores, descrição, evidência, confirmação, visibilidade
    ("Defeso eleitoral 2026 (período oficial)", "Período eleitoral", "2026-07-04", "2026-10-25", "official", ["facebook", "instagram"], ["publicações", "comentários", "interações"],
     "Período oficial de referência (1º turno em 04/10 e 2º turno em 25/10/2026).", "TSE (notícia de julho/2026) e orientação institucional da Unifesspa (PROGEP)", "documented", "public"),
    ("Arquivamento de publicações durante o defeso", "Arquivamento", None, None, "unknown", ["instagram", "facebook"], ["disponibilidade das publicações", "contagem atual"],
     "Ocorrência confirmada pela Ascom. Relação e datas individuais desconhecidas; não se atribui o período do defeso às ações da equipe.", "Informação da Ascom", "confirmed", "administrative"),
    ("Desarquivamento de publicações após o defeso", "Arquivamento", None, None, "unknown", ["instagram", "facebook"], ["disponibilidade das publicações"],
     "Diversas publicações foram desarquivadas após o defeso. Relação e datas individuais desconhecidas.", "Informação da Ascom", "confirmed", "administrative"),
    ("Desativação de comentários", "Bloqueio de comentários", None, None, "unknown", ["instagram", "facebook"], ["comentários", "interações calculadas", "engajamento"],
     "Ocorrência confirmada pela Ascom; datas de início e de reversão pendentes.", "Informação da Ascom; padrão observado nos dados (jul–out/2026)", "confirmed", "administrative"),
    ("Reativação de comentários", "Bloqueio de comentários", None, None, "pending", ["instagram", "facebook"], ["comentários", "interações calculadas"],
     "Data pendente de confirmação.", "—", "pending", "administrative"),
    ("Ressalva metodológica: comentários e interações em jul–out/2026", "Limitação de cobertura", "2026-07-01", "2026-10-31", "confirmed", ["instagram", "facebook"], ["comentários", "interações calculadas"],
     "Valores observados são preservados; não permitem concluir queda de desempenho editorial.", "Decisão institucional de 19/12/2026", "confirmed", "public"),
    ("Interrupção do compartilhamento automático Instagram → Facebook", "Interrupção operacional", None, None, "unknown", ["facebook"], ["publicações de feed do Facebook"],
     "Hipótese operacional (opção encontrada desativada e reativada); data da desativação desconhecida.", "Verificação pessoal do responsável", "hypothesis", "administrative"),
    ("Backfill que substituiu valores originais e zerou stories", "Falha de coleta", "2026-11-09", "2026-11-10", "confirmed", ["facebook", "instagram"], ["feed 2025", "stories 2025"],
     "Commits 159a309 e d54e109.", "Histórico Git", "confirmed", "administrative"),
    ("Série diária legada do Facebook deslocada em 1 dia", "Falha de coleta", "2026-10-02", "2026-11-07", "confirmed", ["facebook"], ["visualizações", "visualizadores", "visitas", "interações diárias"],
     "35 dias rotulados no dia seguinte ao medido.", "Comparação com CSV do Insights", "confirmed", "administrative"),
    ("Instagram: impressões substituídas por visualizações", "Mudança metodológica da plataforma", "2025-04-21", None, "official", ["instagram"], ["visualizações", "impressões"],
     "Impressões descontinuadas (API v22+); visualizações e impressões não são equivalentes.", "Documentação oficial da Meta", "documented", "public"),
    ("Facebook: impressões e fãs de Página substituídos por visualizações", "Mudança metodológica da plataforma", "2025-11-15", None, "official", ["facebook"], ["visualizações", "seguidores"],
     "Métricas de impressões e fãs de Página removidas da API.", "Documentação oficial da Meta", "documented", "public"),
]


def seed(cur):
    n = 0
    for t, cat, a, b, ds, nets, inds, desc, ev, conf, vis in SEED:
        cur.execute("select 1 from inst_core.occurrence where title=%s", (t,))
        if cur.fetchone():
            continue
        cur.execute("""insert into inst_core.occurrence(title, category, start_date, end_date, dates_status, networks, indicators, description, evidence, recorded_by, confirmation, visibility)
                       values (%s,%s,%s,%s,%s,%s,%s,%s,%s,'Claude (registro inicial)',%s,%s)""", (t, cat, a, b, ds, nets, inds, desc, ev, conf, vis))
        n += 1
    return n
