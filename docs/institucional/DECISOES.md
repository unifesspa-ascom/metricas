# Decisões institucionais registradas

## 19/12/2026 — Possíveis duplicidades (12 suspeitas)

- Uma conferência independente comparou os 12 pares de possíveis duplicidades com o inventário institucional e concluiu que representam **18 publicações distintas**, com identificadores, links permanentes, legendas, assuntos e métricas diferentes. A suspeita decorreu apenas de coincidência de horário (em dois dias de 2025, três publicações distintas no mesmo minuto geraram três pares cada).
- Decisão: **manter as 18 publicações individualmente** e encerrar as 12 suspeitas como **falsos positivos**, preservando o histórico da análise. Os totais permanecem inalterados.
- A lista nominal dos IDs fica em arquivo privado de decisões (Drive institucional), não neste repositório.

### Regras para as próximas verificações

1. Coincidência de horário isolada é **evidência fraca** (`evidência fraca (horário isolado)`).
2. Publicações com IDs e links distintos e apenas horário coincidente **não geram pendência prioritária**.
3. A investigação continua possível quando houver outros sinais (`registrar_sinal`), que elevam o grupo a prioridade alta.
4. Nenhum registro é eliminado automaticamente por semelhança textual ou temporal; só duplicidade **comprovada** (identificador, shortcode ou link normalizado em comum) é marcada, e mesmo assim nada é apagado.
5. Suspeitas relacionadas são **agrupadas** (`duplicidades.agrupar`): três publicações no mesmo minuto formam um grupo, não três pendências.

### Aplicação na futura importação autorizada

`duplicidades.aplicar_decisoes(cur, decisoes)` aplica o arquivo privado de decisões **depois** da importação e da detecção: as suspeitas abertas entre os IDs informados passam a `descartada`, com a evidência original preservada e a decisão anexada. Não altera `inclusion_status` nem medições, é idempotente, falha se algum ID não existir e exige papel com permissão de atualização (homologação/administração; o importador não tem). Nada disso foi executado em banco real nesta etapa.
