# Diretriz metodológica: dados oficiais da Meta e regras de agregação

Diretriz institucional (19/12/2026): priorizar os dados oficiais da Meta conforme a definição e a disponibilidade de cada indicador; planilhas manuais e relatórios anteriores são fontes documentais complementares e instrumentos de auditoria histórica (nunca sobrescrevem a base automaticamente).

## Verificação das regras obrigatórias contra a Entrega 1 (código em `main`)
| # | Regra | Situação | Evidência | Lacuna / correção planejada |
|---|---|---|---|---|
| 1 | Nunca apresentar a soma do alcance individual como público único | **Parcial** | Nenhuma saída da planilha soma alcance (somente interações: curtidas+comentários+compartilhamentos+salvos); o painel já tem nota de alcance | Sem trava estrutural: criar catálogo de métricas com `additive_across_publications = false` e agregação só por função controlada (Entrega 2) |
| 2 | Nunca somar alcances diários/mensais/trimestrais | **Parcial** | `daily_activity` guarda alcance diário; a aba "Diário" avisa que não soma | Mesma trava: `additive_over_time = false` para alcance e visualizadores (Entrega 2) |
| 3 | Nunca eliminar visualizações repetidas legítimas | **Atendida** | `views` é gravada como informada, sem deduplicação | Registrar no catálogo que `views` é aditiva e não única |
| 4 | Nunca contar a mesma publicação duas vezes (feed, reels, colaboradores, fontes) | **Atendida, com 1 ressalva** | Publicação única por rede+tipo+ID; equivalência por shortcode e `external_identifier` (7 duplicados do Facebook eliminados) | Ressalva: o casamento por link considera o tipo; o mesmo link importado como `feed` e `reel` com IDs diferentes não é unificado. Tornar o casamento por link independente de feed/reel (Entrega 2) |
| 5 | Nunca somar alcance de Facebook e Instagram | **Parcial** | Nenhuma saída soma redes | `additive_across_networks = false` no catálogo (Entrega 2) |
| 6 | Alcance único sem fonte com a granularidade → n/d com explicação | **Parcial** | CSVs do Insights são diários; não existe valor de período gravado, logo nada é inventado | Falta registro explícito "n/d + motivo" e tabela de métricas de período (`period_metric`) (Entrega 2) |
| 7 | Preservar definição, fonte, janela, data de coleta e método de agregação | **Parcial** | Fonte, lote, data de coleta/extração, texto original (`raw_token`) e hash existem | **Lacuna:** definição, janela temporal e método de agregação não são campos próprios. Criar `metric_definition` e colunas `window`/`aggregation_method` (valor `unspecified` para legado; nunca inferir) |
| 8 | Metricool e Supermetrics não são confirmações independentes se reproduzem a mesma origem Meta | **Parcial** | Ambos estão no nível 2 da hierarquia; nenhuma lógica os trata como confirmação independente | Adicionar `origin_family` (ex.: `meta`) por fonte e contar confirmações independentes por família (Entrega 2) |
| 9 | Incorporar planilhas manuais para auditoria sem sobrescrever | **Atendida** | `manual_record`/`manual_match` separados; nada grava em `publication`/`measurement` por conciliação; nada é homologado por aproximação | Auditoria de fórmulas/duplicidades/omissões de novos arquivos: reaproveitar o leitor (quando as planilhas chegarem) |

## Distinções exigidas × modelo atual
| Conceito | Situação |
|---|---|
| Visualizações totais (inclui repetidas) | Atendido (`views`) |
| Alcance único da conta no período | **Lacuna:** só existe alcance diário; sem registro de período com janela/definição |
| Alcance individual da publicação | Atendido (`measurement.reach`) |
| Contas únicas engajadas | **Lacuna:** métrica não existe no modelo |
| Interações totais | Atendido (`interactions_platform` do Insights; interações calculadas separadas) |
| Publicações únicas | Atendido |
| Próprias × colaborações | Atendido (`authorship_class`) |
| Seguidores conquistados, perdidos, estoque | **Lacuna:** só o fluxo líquido diário do Insights (`followers_flow`) |

## Correções (planejadas, fora do escopo dos merges atuais)
1. Migração 006: `metric_definition` (escopo conta/publicação, população medida, janela, aditividade no tempo/entre publicações/entre redes, definição oficial) e colunas de janela/método nas medições (legado = `unspecified`).
2. Função controlada de agregação que recusa somas não aditivas e devolve n/d com motivo.
3. `period_metric` para valores de período (alcance único da conta, contas engajadas) vindos de fonte oficial com a mesma granularidade.
4. `origin_family` por fonte e contagem de confirmações independentes.
5. Métricas de seguidores: conquistados, perdidos e estoque, separadas do fluxo líquido.
6. Casamento por link independente de feed/reel.
7. Testes de regressão para cada regra.
