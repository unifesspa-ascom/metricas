# Plano de conclusão do programa (19/12/2026)

Percentual = (critérios de aceite atendidos ÷ total de critérios da etapa), estimado, não medido por ferramenta.

| Etapa | Objetivo | Situação atual | % | Dependências | Falta implementar | Decisões do usuário | Esforço | Critérios de aceite | Classificação |
|---|---|---|---|---|---|---|---|---|---|
| E0 Fundação/auditoria | Inventário e regras | Concluída | 100 | – | – | – | – | Auditoria aprovada | Indispensável |
| Entrega 1 – Base institucional (implantação, importações, Insights, proteção do histórico, is_comment_enabled) | Base `inst_*` com hierarquia de fontes | Código integrado (#47–#50), testado; **não implantada** | 70 | Decisão Supabase | Implantar; agendar importações (GitHub Actions); migração 006 (metodologia); importar Insights oficial | Projeto Supabase gratuito separado vs. schemas no atual | 2–3 sessões | Importação idempotente; backup/restauração testados; planilhas geradas; regressões verdes | Indispensável |
| E1 Shell/navegação | Estrutura do painel | Concluída | 100 | – | – | – | – | Publicada | Indispensável |
| E2 Filtros | Filtros globais | Concluída | 100 | – | – | – | – | Publicada | Indispensável |
| Entrega 2 – E3 Visão geral + E4 (Facebook e Instagram) | Páginas por rede | PR #46 aberto (limpo); E4 não iniciada | 35 | Revisão do #46; medições da Graph API | Concluir E3; E4 (FB e IG) | Aprovar #46 | 2–3 sessões | Testes Python/Node/navegador; acessibilidade | Indispensável |
| Monitoramento Graph API / PR #44 | Medir `Retry`/limites; coleta de stories | #45 integrado; #44 aberto (conflito) | 60 | Janela de medição até 25/12 | Resolver #44 só se a medição justificar | Manter 3 h ou 1 h | 0,5 sessão | Medição sem estouro de limite | Indispensável (decisão) |
| E5 Análise estratégica | Leituras e comparações | Não iniciada | 0 | Entrega 2 | Telas e regras de comparação sem soma indevida | Quais comparações | 2 sessões | Regras de agregação da diretriz atendidas | Melhoria futura |
| E6 Status das coletas / indicador RGI | Status e RGI | Concluída e publicada | 95 | – | Nenhuma obrigatória | – | – | Funcionando em produção | Indispensável |
| E7 Relatórios e exportações; geração automática da planilha | Relatórios e planilha institucional | Gerador existe; sem agendamento | 30 | Entrega 1 implantada | Exportações; agendamento da planilha interna; pública só com publicação autorizada | Quais relatórios | 2 sessões | Planilha sem erros de fórmula; pública só com decisão de publicação | Indispensável |
| E8 Homologação, fechamento trimestral, documentação | Fechar trimestres e manter | Modelo pronto; fluxo não usado | 25 | Entregas 1 e 2 | Rotina trimestral; manual; manutenção | Responsável pela homologação | 1–2 sessões | Trimestre fechado com auditoria | Indispensável |

## Automações e dependência de sessão do Claude
- Dependem de sessão: apenas os 3 lembretes `send_later` do monitoramento da Graph API (22/12, 21/12 e 25/12 às 22:00 UTC). Tornar independentes: trocar por tarefa agendada no GitHub Actions que abra uma issue de aviso, ou calendário da equipe.
- Independentes: `update-stories` (a cada 3 h), catálogo, métricas diárias, observações de conta e auditoria de fontes, todos em GitHub Actions.

## Quantas entregas faltam
**5**, para uma primeira versão institucional completa, operacional e sustentável: Entrega 1 (concluir implantação, ~70% feita), Entrega 2 (E3+E4), Entrega 3 (E5), Entrega 4 (E7) e Entrega 5 (E8). Mínimo indispensável para o lançamento: Entregas 1, 2, 4 e 5; a 3 pode ficar para depois.
