# E6 — Diagnóstico das stories (somente leitura)

Nenhuma coleta real foi executada, nenhum coletor, workflow ou automação externa foi alterado, e os limites (6 h / 12 h) **não** foram mudados para remover alertas.

## 1. Stories do Instagram (Meta) — intervalos de ~9 h com agendamento de 3 h
Rotina `update-stories` (cron `17 0,3,6,9,12,15,18,21 * * *`, 8 execuções/dia previstas).

| Medida (12/11 a 18/12/2026) | Valor |
|---|---|
| Execuções agendadas observadas / manuais | 64 / 2 |
| Falhas, cancelamentos ou puladas | **0** |
| Esperado (8/dia) × observado | ~288 × ~66 (≈ 22%) |
| Intervalo médio / máximo entre execuções | 13,5 h / 28,9 h |
| Intervalos > 6 h | 61 |
| Atraso de início sobre o horário previsto | mediana 87 min, p90 154 min, máx 178 min |
| Duração de cada execução | mediana 22 s, máx 50 s |

**Conclusão:** não há falha do coletor nem cancelamentos: toda execução que ocorre dá certo e é rápida. A causa é o **agendador do GitHub Actions**, que é "melhor esforço": descarta ou atrasa execuções agendadas (com atrasos de início de até quase 3 h). Por isso a cadência real fica em ~2 execuções/dia, e a regra de 6 h gera atraso quando passa dessa janela. O painel passa a mostrar a cadência observada em cada rotina do GitHub ("nos últimos 30 dias o GitHub iniciou X execuções agendadas, previstas Y; maior intervalo Z h"), distinguindo atraso de agendamento de falha de coleta.
**Opções (decisão do responsável, não aplicadas):** aceitar a cadência real; mover a rotina para um agendador externo confiável; acionar também por `workflow_dispatch`. Alterar o cron não resolve o descarte.

## 2. Stories do Facebook — sem atualização desde 16/12
- `metricool-facebook-stories-2026-q4.json`: **um único commit** no histórico (PR #22, integração, 16/12 16:29 BRT); `collected_on` 16/12; 218 linhas; story mais recente 15/12. Não há commits "Atualiza metricool-facebook-stories…" em 17/12 ou 18/12. O arquivo equivalente do Instagram recebeu commits diários (17/12 08:43, 18/12 08:10).
- Supabase `metricas_facebook_stories_resumos`: 1 linha (2026 T4), `sincronizado_em` 16/12 19:27Z (≈ 2 min antes do commit da integração), `metricool_coleta` 16/12, 218 registros, último registro 15/12.
- **Arquivo e Supabase concordam exatamente** (mesma data e mesma contagem): ambos estão congelados no instantâneo manual de 16/12. Não é divergência entre eles.
- **Hipóteses não confirmadas** (sem acesso aos logs da automação externa): a etapa 4 ("stories do Facebook + Supabase") da automação diária das 08h não gerou novo commit/sincronização desde a integração — por ainda não estar ativa/configurada ou por não ter produzido alterações. Para confirmar é preciso ver o histórico da automação ou executar a etapa 4 (decisão do responsável).
- O painel classifica como **atraso** (regra de 36 h), não falha, mantendo os dados de 15/12 visíveis com a data.
