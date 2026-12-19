# Migração 006 — metodologia institucional

Aditiva e idempotente (`institucional/sql/006_metodologia.sql`). Nenhum valor histórico é alterado; valores brutos permanecem como recebidos.

## O que a migração acrescenta
- **Dicionário de métricas versionado** (`inst_core.metric_definition`): nome institucional e da plataforma, definição, rede, origem primária, ferramenta, objeto medido, unidade, granularidade, janela, regra de agregação, data de consulta, versão, vigência, cobertura, limitações e referência oficial. Definições são imutáveis (só se encerra a vigência); mudanças criam nova versão e cada medição nova guarda a versão vigente na data.
- **Proteção contra agregações indevidas** no banco: `can_aggregate`, `assert_aggregable`, `consolidate_account`, `consolidate_publications`, `consolidate_networks`; gatilho na homologação (`aggregation_method` + `metric_key`); verificação das fórmulas de exportação (`institucional/agregacao.py`). Alcance único, contas engajadas, estoques, taxas e saldos nunca são somados entre dias, publicações, redes, fontes ou snapshots; sem valor oficial da janela o resultado é n/d com o motivo.
- **Indicadores de conta por período** (`inst_core.period_metric`, somente inclusão): alcance único, contas engajadas, visualizações, interações, visitas, cliques, seguidores conquistados, perdidos, saldo e estoque (estoque exige data). Saldo líquido não é conquistados.
- **Procedência**: `source_provenance` separa origem primária (Meta) de ferramenta (Graph API, exportação do Insights, Metricool, Supermetrics); `measurement_agreement` só considera confirmação independente entre grupos distintos.
- **Duplicidade**: feed e reel são a mesma família; a resolução usa shortcode, link normalizado, ID exato e identificadores equivalentes documentados. Duplicidade comprovada é marcada (`duplicate`), nunca excluída; possível duplicidade só fica registrada (`duplicate_finding`) para decisão humana. Vínculo entre redes (`publication_link`) e componentes de carrossel (`publication_component`) preservam a relação sem unificar publicações.
- **Auditoria manual futura** (`manual_audit_finding`): duplicidades, omissões, fórmulas, alcances somados, divergências, colaborações e arquivamentos, sem alterar dados.
- **Matriz de disponibilidade** (`metric_availability`) por indicador, rede, fonte, granularidade e janela, com evidência; lacunas permanecem n/d.

## Interface
A interface deve consumir apenas as funções de consolidação acima. A integração do painel faz parte da etapa de implantação (fora desta migração).

## Reversão
`git revert` do merge; em banco já migrado, a 006 só acrescenta objetos (remoção por `drop` dos novos objetos; dados anteriores intactos).
