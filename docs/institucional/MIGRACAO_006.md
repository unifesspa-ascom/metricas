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

## Ajustes da revisão independente (mesma migração 006)

- **Coluna "Seguidores" dos Insights**: mantida como indicador de **definição provisória** (`followers_flow_provisional`). Nos dias comparados coincide com "conquistados" das ferramentas e não com o saldo, mas não há documentação oficial que a confirme; por isso não é somada, não é convertida em saldo/conquistados e não pode ser homologada. Disponibilidade do dado (confirmada) é registrada separada da confirmação do significado (provisório). Evidências ficam em `definition_evidence`.
- **Proteção de agregação**: não existe mais atalho para método ausente. Novas homologações exigem método válido; somas exigem métrica do dicionário com agregação permitida na vigência; "valor oficial da janela" exige observação compatível (rede, métrica, fonte, período e valor); contagens exigem critério de unicidade; método manual exige evidência (e tratamento institucional específico para métricas não aditivas); cobertura parcial nunca é "validada". Registros anteriores à 006 permanecem como `legado`, sem homologação automática. Criação, transição de estado, retificação e decisão de publicação são revalidadas.
- **Cobertura parcial**: `consolidate_publications` devolve elegíveis, com e sem medição válida, percentual, situação (`completo`, `parcial`, `indisponivel`, `inventario_vazio`, `nd`, `definicao_mista`), motivo, situação do inventário e ressalva. Parcial nunca é apresentado como total; cobertura da métrica é distinta da completude do inventário.
- **Dicionário e histórico**: consolidações usam a versão da definição vigente no período; janelas que cruzam versões retornam `definicao_mista`; registros sem definição original comprovada mantêm ressalva.
- **Planilha interna**: novas abas "Cobertura das métricas" e "Evidências de definição".
- **Testes**: Python deve ser executado com `PYTHONDONTWRITEBYTECODE=1` (ou `python -B`), como no CI; sem isso, `tests/test_posts_workflow.py` falha porque o Python grava `__pycache__` no repositório temporário do teste e o guard enxerga árvore suja. Falha preexistente, independe desta migração.
