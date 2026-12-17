# Preparação 2027 — fase 1: Graph API
- Configuração única: scripts/meta_graph_config.py; produção v26.0 após diagnóstico real de 16/12/2026 (run 49923466350). Baseline v21.0 (v21.0 expira em 21/01/2027; calendário oficial https://developers.facebook.com/docs/graph-api/changelog/versions).
- O workflow manual "Compatibilidade Meta Graph (somente leitura)" testa o contrato e compara endpoints; não atualiza arquivos nem imprime payloads ou tokens. Resultado de cada métrica é evidência, não certificação de cobertura.
- Stories: fonte registra a versão original; cada execução registra a própria versão e cada observação confirmada tem de corresponder à execução. Não reescrever registros históricos.
- Diagnóstico: 30 GETs por versão; os inventários Facebook/Instagram, métricas de visualização e stories do Instagram na v26 retornaram dados. As impressões antigas e post_engaged_users falharam nas duas versões (HTTP 400, código 100). Reações e follows_and_unfollows retornaram sem escalar e exigem teste de resposta estruturada. Execuções subsequentes confirmaram a coleta e a recuperação direta de visualizações do Facebook.
- Facebook: post_media_view e post_total_media_view_unique são métricas de visualizações e visualizadores; não sobrescrever impressões/alcance históricos com os novos campos. Gravar separadamente como views e viewers; fallback de impressões retirado nos scripts de conta. O painel complementa valores ausentes com correspondência exata de ID e data, sem misturar alcance/visualizadores. Em 16/12/2026, as 28 publicações Q4 da lista Metricool foram conciliadas (15.978 visualizações na coleta verificada).
- Virada: teste da meia-noite civil de Brasília; manter 2026 Q4 selecionável e 2027 Q1 sem dados como indisponível. Verificar automação Metricool, sincronização de resumos RGI e backup independente.
- Fases seguintes: ausência vs zero; integridade e restauração de backup; captura dos seguidores ganhos/perdidos, skip rate de reels e colaboração quando a API confirmar suporte; panorama geral, relatórios por rede e RGI (ASCOM-I02, sem campanhas). Não somar alcance único entre redes/conteúdos/dias; não certificar resultado institucional via contagem parcial.

## Continuidade do inventário
- Na ausência de registros Metricool para uma rede/trimestre aberto a partir de Q4/2026, o painel e RGI utilizam o inventário direto Meta, explicitamente parcial. Não combinam listas Metricool e Meta; IDs do Instagram diferem entre as fontes.
- Testes de precedência, rede ausente, virada de ano e preservação do histórico. A lista Metricool não vazia permanece preferencial; o fallback não garante recuperação de buracos nessa lista.
- Backup independente configurado no repositório privado clipping-backup, com workflow próprio, diário às 22h30 BRT. Preserva JSON públicos e exportação lógica das cinco tabelas métricas, criptografada com age. A decriptação com a chave privada e a restauração integral do banco em ambiente isolado ainda precisam de validação. Próxima prioridade: acompanhamento da sincronização RGI e auditoria dos valores ausentes.

## Auditoria de lacunas — 16/12/2026
- Coleta de conta antiga: respostas vazias, datas diferentes, contadores inválidos e falhas não devem gerar zeros. Históricos de stories não são reconstruídos do endpoint de feed. Resumos legados consolidados preservados. A rotina permanece somente observação, arquivo de conta legado datado de 11/11/2026; reativação exige validação da janela diária e de contratos Meta.
- Q4 bruto Metricool: Instagram 86/86 views; 85/86 shares; 73 valores zero de impressões entre 86 registros (sem confirmação de significado, não reclassificar automaticamente). Facebook 28/28 visualizações e visualizadores recuperados via correspondência Meta, preservando registros e fontes. Auditoria diária somente leitura no resumo do workflow.
- Exportações e análise sugerida distinguem métrica ausente, zero informado e soma parcial. Comparativo identifica inventário parcial. Próxima etapa: validar as métricas de conta atuais, incluindo seguidores ganhos/perdidos.


## Recuperação de séries — 17/12/2026
- Coleta pontual Supermetrics: 730 dias de seguidores Facebook desde 17/12/2024; 77 dias de métricas de conta por rede no Q4/2026; 13 reels com abandono e tempo médio assistido. Metricool retornou ganhos e perdas Instagram em 75 dias, inclusive anteriores à primeira conexão conhecida. Não há total histórico Instagram anterior a 13/11 nesta recuperação.
- A nova seção Evolução da conta usa séries separadas, cobre filtros de período e distingue ausência de zero, com testes de virada para 2027. Mantém a coleta diária Meta de totais e aceita snapshots trimestrais Metricool por rede. Veja o README para esquema e limitações.
- Pendentes: confirmar execução contínua e disponibilidade futura da coleta complementar, verificar publicações colaborativas, validar restauração de backup e definir inclusão das novas métricas nos relatórios PDF/RGI.


## Ampliação do acervo Instagram e colaborações — 17/12/2026

O Supermetrics será usado para recuperação pontual enquanto houver acesso, **não é uma dependência diária de 2027**. O arquivo de recuperação contém agora:

- 729 observações diárias de alcance do Instagram (18/12/2024–16/12/2026; alcance não aditivo).
- 484 observações utilizáveis de visualizações de conteúdo (20/08/2025–16/12/2026) e 199 de contas engajadas (01/06–16/12/2026). Zeros anteriores marcados como não validados, preservados em campos separados: não comprovam ausência de atividade. Métricas de alcance e contas engajadas não devem ser somadas.
- 348 dias de ganhos e perdas de seguidores Metricool (01/01–14/12/2026), com 32 dias de totais históricos como antes. Zeros artificiais isolados no último dia das consultas antigas não foram promovidos a observações. Também foram preservadas 405 observações de visualizações da conta Metricool, separadas das do Supermetrics devido ao escopo.
- 143 reels com taxa de abandono e tempo assistido, 130 adicionais nos períodos anteriores ao Q4. IDs dos registros novos são os informados na fonte; o acervo consolidado não foi substituído.

**Colaborações:** conector Instagram CL do Metricool (IGCL01/03/05/08/09/10–15), observado em 17/12/2026. 74 publicações em setembro (Q3), 96 no Q4 até 16/12; Q1 e Q2 retornaram nenhuma linha, não prova de ausência. Os 96 IDs/shortcodes do Q4 não coincidiram com os inventários de feed/reels Metricool, Meta direta ou Supermetrics consultados. O campo Supermetrics media_collaborators retornou vazio para 88 linhas no Q4, não serve para recuperar posts de terceiros onde a Unifesspa é colaboradora. A seção separada aceita snapshots trimestrais historico/data/metricool-collabs-YYYY-qN.json, schema_version 1, source Metricool, connector CL, collected_on, start/end, records de id/date/url/collaborator/type/metrics. Contadores compartilhados jamais agregados com os próprios; ausência de views permanece null. Não contar como RGI sem definição institucional do indicador. Sem conexão ou histórico confirmado, não tratar lista vazia como zero real.

Referências oficiais:
- https://help.metricool.com/pt/metricas-de-colaboracoes-do-instagram-9dhlt
- https://help.metricool.com/why-views-are-missing-for-instagram-collaborative-posts-zcij2
- https://docs.supermetrics.com/v1/docs/good-to-know-about-instagram-insights

A recuperação inicial de colaborações foi pontual. A automação diária externa das 08h recebeu a etapa 7 independente para capturar colaborações trimestrais via Metricool (CL), inclusive a virada de trimestre. A consulta de 03–16/12/2026 retornou os mesmos 14 IDs da consulta ampla de Q4. A primeira execução agendada ainda precisa ser verificada. O Supermetrics não integra a automação contínua. As séries recuperadas são acessíveis no panorama; não alteram PDFs, RGI, publicações próprias nem as tabelas Supabase.

## Análise estratégica e relatórios complementares — 17/12/2026

O painel tem três funções independentes: análise das redes (panorama, evolução, público, análise estratégica, colaborações), gerador de relatórios PDF das redes, e indicador RGI (aba própria e sincronização Supabase). A seção Análise estratégica respeita o trimestre ou mês escolhido; o gerador anexa um resumo de métricas observadas do período selecionado, sem modificar as contagens originais do relatório ou o RGI. Nos relatórios anuais, o anexo usa somente trimestres consolidados incluídos pelo relatório base.

Snapshot `historico/data/metricool-strategy-YYYY-qN.json`, schema_version 1, source Metricool, collected_on/start/end, coverage observed_only, records: igDaily (IGEV05,06), fbDaily (FBEV03,46,49), igPost (IGPO29), igReels (IGRE24,25,27,28,29,30), fbPost (FBPO09,26–31), hashtags (IGHT03–06). Métricas são registradas por ID de campo, em séries independentes; views de conta não são somadas às de publicações; alcances diários não são somados. Cliques/reações/seguidores atribuídos são observações acumuladas por publicação e não equivalem a ganhos totais da conta. Taxas de reels correspondem a registros individuais, não são somadas nem estimadas; unidade do tempo médio permanece como valor retornado enquanto não estiver confirmada no conector. IGRE27 não teve valor nos testes. Hashtags são uma fotografia trimestral de publicações de feed, não causalidade ou soma por hashtag; não aparecem no filtro mensal. A fotografia demográfica `metricool-demographics-YYYY-MM.json` (records age/gender/count e collected_on) distingue gênero não informado e usa a soma dos grupos disponíveis, não o total oficial de seguidores; não é retroprojetada e não compõe o PDF histórico.

| Consultas 2026 | Q1 | Q2 | Q3 | Q4 parcial |
|---|---:|---:|---:|---:|
| Dias com visualizações Instagram | 90 | 91 | 92 | 76 |
| Dias com visualizações Facebook | 90 | 91 | 92 | 76 |
| Posts Instagram com coleta complementar | 0 | 14 | 66 | 73 |
| Reels Instagram com coleta complementar | 0 | 5 | 13 | 13 |
| Posts Facebook com coleta complementar | 0 | 0 | 27 | 28 |
| Hashtags observadas | 0 | 26 | 184 | 187 |

Zero nesta tabela de cobertura significa nenhuma linha recuperada, não ausência de atividade. A fonte devolveu alguns zeros isolados da última data das consultas antigas; campos sem nenhuma observação positiva foram mantidos indisponíveis. O total de 42.019 na fotografia demográfica de 17/12/2026 é a base dos grupos retornados. Preservamos Meta e Supermetrics como séries distintas; não há dependência cotidiana do Supermetrics. A etapa 8 da automação Metricool às 08h foi configurada para atualizar snapshots trimestrais e mensais, preservando dados anteriores; a primeira execução efetiva precisa ser verificada. Os conectores PF/AC, métricas de Facebook reels, idioma e benchmarking não tiveram dados nos testes: não foram incluídos como indicadores ativos. O benchmarking exige selecionar e cadastrar perfis comparáveis. Referência para hashtags/visualizações: https://help.metricool.com/pt/metricas-do-instagram-ght51.

Testes específicos: `node --test tests/test_strategy.cjs tests/test_account_recovery.cjs` (9 testes). O teste histórico completo precisa da base consolidada presente no checkout; validação visual do PDF e implantação GitHub Pages pendentes.


## Auditoria diária de fontes e acompanhamento de stories — 17/12/2026

- `scripts/audit_sources.py`: somente leitura, compara snapshots disponíveis de feed/reels Graph x Metricool (Instagram por shortcode do permalink e data civil; Facebook por ID e data). Duplicatas ambíguas, datas divergentes e campos ausentes não entram no cálculo. Tolerância descritiva max(1 unidade, 5% da fonte A), não regra de substituição. Também compara séries diárias Supermetrics recuperadas x Metricool, sem somar alcance diário.
- Stories: conciliação por ID, última observação de alcance confirmada da Graph, idade da captura, alcance orgânico Metricool, diferenças e zeros conflitantes por data. Não compara impressões e views, nem trata alcance observado antes de 24 horas como valor final. Teste nos snapshots reais Q4 encontrou 199 IDs comuns, 5 zeros Metricool com Meta positiva. Feed Instagram: 86 links comuns, 85 com mesma data civil; o registro com data divergente é excluído da comparação automática. A auditoria não modifica dados, RGI, Supabase, credenciais nem relatórios.
- Workflow `audit-social-sources.yml` diário às 12h37 de Brasília e manual; somente leitura, resumo do GitHub Actions e artefatos JSON/Markdown por 30 dias. Na primeira semana de cada trimestre audita também o anterior. Não depende de uma assinatura Supermetrics ativa: usa somente a recuperação versionada.
- Workflow de stories: intervalo agendado reduzido de seis para três horas (oito execuções previstas por dia, minuto 17). Mantém o limite por execução de 100 GETs e 5 páginas, a concorrência, o contrato de validação e o histórico append-only. Aumenta chamadas e commits potenciais; monitore quotas, atrasos e duração. GitHub Actions e o endpoint de stories não garantem captura final em 24h; não há cálculo de alcance após expiração.
- CSVs exportados do Meta Business Suite/Insights: manter arquivos originais privados, sem publicar no repositório. Quando recebidos, revisar cabeçalho, rede/tipo de conteúdo, datas/fuso, IDs/links, escopo orgânico/pago, granularidade, unidade e métricas; construir mapeamento explícito conforme o layout real e comparar sem modificar os dados consolidados. Não adivinhar colunas antes de receber amostras.

Execução local: `python -B scripts/audit_sources.py --year 2026 --quarter 4 --format markdown`. Cinco testes específicos aprovados (`python -B -m unittest discover -s tests -p test_audit_sources.py`), além da corrida sobre snapshots reais; testes do coletor stories não puderam rodar localmente por falta de requests. Primeiras execuções agendadas e consumo de cota ainda precisam ser confirmados.
