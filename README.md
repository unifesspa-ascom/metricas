# Painel de métricas | ASCOM Unifesspa

Monitoramento institucional de Facebook e Instagram, exploração de publicações e
stories, relatórios mensais/trimestrais e apoio ao Relatório de Gestão Integrado
(RGI).

- [Painel de métricas](https://unifesspa-ascom.github.io/metricas/)
- [Indicador RGI](https://unifesspa-ascom.github.io/metricas/rgi.html)
- [Preparação para 2027](docs/PREPARACAO-2027.md)
- [Metodologia RGI](docs/RGI.md)
- [Importação do histórico](historico/README.md)

## Recorte temporal (decisão institucional)

O painel oficial considera **exclusivamente dados a partir de 1º de janeiro de 2025**:

- 2024 não aparece nos seletores de ano (painel, exportação e relatório), indicadores, gráficos, comparativos, análises estratégicas, relatórios PDF e CSV/XLSX, nem no Indicador RGI (`rgi.html`).
- Não há comparação de 2025 com 2024 (nem variação trimestral 2025 Q1 × 2024 Q4).
- Consultas de 2024 por parâmetros de URL não são possíveis: a única entrada de URL é `?rede=`, e o ano só é lido dos seletores, que não oferecem 2024; `FEATURES.config` rejeita anos < 2025.
- Sem limite superior: exercícios futuros (2027, 2028…) entram automaticamente.
- Os arquivos históricos de 2024 **permanecem integralmente** no repositório (`historico/data/*`, hash do manifesto inalterado) e no banco; o recorte é aplicado só na leitura (`applyTemporalCut` em `historico/interface/features.js`, também na página legada `historico/index.html`). Dados de 2025 em diante guardados nos mesmos arquivos não são afetados.
- Reverter: remover a chamada `applyTemporalCut` nos dois pontos de carga de `historico/interface/app.js`, a constante `MIN_YEAR` em `features.js`, o filtro de `rgi.js` e `strategy.js`/`accounts.js` (`year<2025`).
- Testes: `tests/test_temporal_cut.cjs` e os testes `recorte:` em `tests/browser/painel.browser.cjs`.

### D1 (zeros de 2024 → n/d): retirada
Os zeros tratados pela D1 estavam todos em 2024 Q1–Q2, período que não é mais exibido; a regra (e seu registro) foi removida para não manter lógica desnecessária. O histórico documental está em `docs/REVISAO-D1-ZEROS-NAO-COLETADOS.md`. **Pendente da Ascom:** confirmar a origem das planilhas históricas (a planilha não está no repositório). Em 2025 em diante, as impressões do Facebook (coluna zerada em todos os registros) continuam como informadas na planilha; a validação dessa origem também depende da Ascom.

### D5 · cabeçalho `source.api_version` de `dados/stories.json`
Foi acrescentado `source.api_version_initial` (= `v21.0`, versão do contrato inicial). `api_version` foi mantido por compatibilidade; a versão efetiva de cada coleta continua em `runs[].api_version` e `metrics[].api_version` (nenhum registro histórico recebeu versão nova). Migração feita por `scripts/migrate_stories_header.py` (offline, não repetível).

## Arquitetura e fontes

O painel é estático (GitHub Pages), sem servidor de aplicação ou build. A
interface principal está em `index.html` e `historico/interface/`; a rota
`historico/` é uma interface legada de consulta ao acervo.

| Fonte | Finalidade |
|---|---|
| `historico/data/` | Acervo consolidado de 2024 a Q3/2026, importado das planilhas oficiais; precedência sobre outras fontes. |
| `historico/data/metricool-publicacoes-AAAA-qN.json` | Lista do feed por trimestre não consolidado, atualizada pela automação Metricool. |
| `dados/posts.json` | Inventário direto Meta de publicações de ambas as redes; visualizações e visualizadores do Facebook e alternativa de inventário. |
| `dados/metricas.json` | Coleta direta de métricas de conta. |
| `dados/stories.json` | Observações diretas dos stories do Instagram. |
| Supabase | Resumos RGI e armazenamento de stories, sem migração integral das métricas. |

### Regras de qualidade

- Trimestres consolidados nunca são substituídos por coletas recentes.
- Desde Q4/2026, valores ausentes de visualizações/visualizadores do Facebook
  podem ser complementados por ID exato e data de publicação na Meta. Valores
  já confirmados, inclusive zero, não são sobrescritos. O suplemento histórico
  do Supermetrics é uma última alternativa, não uma dependência diária.
- Se não houver nenhuma publicação Metricool para uma rede/trimestre aberto,
  o painel e o gerador de RGI usam o inventário Meta para aquela rede/trimestre.
  Não se misturam listas de fontes diferentes: os IDs de Instagram não são
  diretamente intercambiáveis. Uma lista Metricool não vazia continua tendo
  precedência, ainda que possa estar incompleta.
- A fonte alternativa é parcial e explicitamente identificada; não é evidência
  de cobertura completa. Dados ausentes são `null`/n/d, não zero. Formatos
  desconhecidos não são adivinhados.
- Visualizações, impressões, alcance e visualizadores são grandezas distintas.
  Não somar alcance único entre publicações, períodos ou redes. Algumas
  métricas de publicações são cumulativas desde a postagem.
- Stories representam capturas observadas. Facebook stories e dados mais ricos
  de audiência/publicações ainda dependem de outras coletas, inclusive Metricool.
- Os relatórios anuais comparáveis usam trimestres consolidados em comum.
  O RGI é apoio à apuração, não publicação oficial do indicador G7; campanhas
  institucionais estão fora do escopo.

## Coleta e operação

| Rotina | Agendamento (Brasília) |
|---|---|
| `update-metrics.yml` | Diariamente às 09h17; publica inventário Meta, observa métricas de conta sem publicar e audita as lacunas. |
| `update-stories.yml` | A cada 3 horas, minuto 17. |
| Automação externa "Atualize o painel Metricool" | Diariamente, 08h; arquivos Metricool e etapa independente de sincronização RGI. |
| `meta-graph-compatibility.yml` | Manual; diagnóstico somente leitura. |

Os horários de GitHub Actions são previstos, sujeitos a atrasos do serviço.
A versão de produção da Graph API está centralizada em
`scripts/meta_graph_config.py` (v26.0, validada em 16/12/2026).
Tokens e credenciais de serviço devem permanecer nos secrets das automações,
nunca nos arquivos publicados. O Supabase expõe somente o acesso previsto
pelas respectivas políticas; credenciais privilegiadas ficam fora do navegador.

A seleção temporal segue a data civil de Brasília: em 01/01/2027 abre Q1/2027,
mantendo Q4/2026 acessível. Trimestre sem observações deve aparecer indisponível
até a chegada de dados. A autonomia é parcial: o agendamento, as credenciais
e o acesso às fontes precisam continuar ativos.

## Backup e recuperação

O backup diário das métricas roda às 22h30 (Brasília), no repositório privado
`unifesspa-ascom/clipping-backup`, em workflow e pasta exclusivos
(`backup-metricas.yml`, `metricas-backup/current/`). Copia os JSON públicos
de `dados/` e `historico/data/`, com hashes SHA-256 e commit de origem, e
exporta as cinco tabelas de métricas do Supabase em arquivo age criptografado.
As versões são preservadas pelo histórico Git. Não altera o backup editorial,
nem exporta Auth, secrets ou políticas RLS. Consulte o [guia privado de
restauração](https://github.com/unifesspa-ascom/clipping-backup/blob/main/METRICAS.md).

Os testes automatizados verificam a integridade e recompõem os arquivos
públicos em área isolada. A recuperação do banco criptografado exige a chave
privada age mantida fora do GitHub; teste de decriptação e restauração integral
do banco ainda precisam de validação independente.

## Qualidade dos dados e lacunas

Zero é um contador explicitamente informado; ausência, resposta vazia,
contador inválido ou falta de data correspondente são indisponibilidade.
Somente registros válidos entram nas somas. Somas parciais informam a
cobertura; inventário parcial não se torna completo porque todos os seus
registros têm dado. CSV/XLSX preservam campos em branco quando indisponíveis;
o CSV de resumo inclui contagem com valor, total de registros e situação.

Os coletores de conta não devem repetir o último valor para preencher
outro dia, interpretar resposta vazia como zero ou usar o endpoint de feed
como inventário de stories. Novos resumos de conta não preenchem métricas
desconhecidas com zero; o histórico consolidado não é reescrito. A atribuição
da série diária usa a data civil do timestamp em Brasília, sem buscar valor
de outro dia; a semântica específica dos timestamps da Meta ainda precisa
ser confirmada antes de ativar a publicação de métricas de conta.

`python3 scripts/audit_missing_metrics.py --year 2026 --quarter 4` gera diagnóstico
somente leitura dos arquivos publicados: quantidades válidas, zeros explícitos,
ausências, inválidos e correspondências exatas do Facebook. O workflow diário
publica esse diagnóstico no resumo do job, sem alterar os JSON. O diagnóstico
de Metricool examina o arquivo bruto, anterior à complementação Meta.

O arquivo legado `dados/metricas.json` estava datado de 11/11/2026 na auditoria
de 16/12/2026. A rotina de conta continua em observação isolada, sem publicar
o arquivo, até validação de contrato, completude e preservação das séries.
O painel principal utiliza os inventários de publicações/stories e snapshots
Metricool, não este arquivo legado como total atualizado de conta.

## Filtros e comparações (E2 da modernização)

Barra de filtros única (ano, tipo de período, trimestre, mês, formato, comparar com), URL compartilhável
(`?ano=2026&tipo=mes&tri=3&mes=8&rede=instagram&formato=reel&comparar=anterior`) e painel “Comparação de períodos” com
bloqueio de períodos incompletos e do recorte anterior a 2025. Regras, matrizes e decisões pendentes:
`docs/modernizacao/E2-FILTROS.md`. Testes: `tests/test_periodos.cjs`, `tests/test_filtros_e2.cjs`, `tests/browser/filtros.browser.cjs`.

## Shell e navegação (E1 da modernização)

Cabeçalho, menu lateral e grade de página seguem a identidade do Clipping ASCOM (`historico/interface/shell.css`),
com largura fluida e menu recolhível no celular. Os destinos do menu ficam no registro `historico/interface/navegacao.js`
(sete destinos aprovados; os ainda não implementados — Visão geral e Status das coletas — permanecem ocultos).
Detalhes e reversão: `docs/modernizacao/E1-SHELL.md`; plano completo: `docs/modernizacao/PLANEJAMENTO.md`.
Testes: `tests/test_shell_e1.cjs` e `tests/browser/shell.browser.cjs` (a verificação com Montserrat carregada usa
`npm install --no-save @fontsource/montserrat` e é ignorada se o pacote não estiver instalado).

## Desenvolvimento e testes

Na raiz, sirva o conteúdo por HTTP (não use file://):

```bash
python3 -m http.server 8765 --bind 127.0.0.1
```

Abra http://127.0.0.1:8765/. Para testar as regras de integridade:
```bash
node --test tests/*.cjs
python3 -m unittest discover -s tests
```
Testes de navegador (index.html real, 4 resoluções, axe-core, exportação), offline e com o
Supabase interceptado: `npm install --no-save playwright axe-core` e `node --test tests/browser/*.cjs`.
Totais exatos de dados atualizados diariamente ficam congelados em `tests/fixtures/`; a integridade
dos dados reais é verificada, sem totais fixos, em `tests/test_real_data_integrity.cjs`. O CI
(`.github/workflows/tests.yml`) roda tudo em pull requests e pushes, sem credenciais.

A importação histórica usa Python 3.10+ e openpyxl. Consulte o README do acervo
antes de importar ou substituir arquivos consolidados.

Para gerar os resumos RGI, execute `python3 scripts/rgi_snapshot.py`.
A opção `--sql` gera SQL de atualização, não executa o banco.

## Estado em 16/12/2026

> Registro datado: os números desta seção descrevem a coleta de 16/12/2026 e não são atualizados
> automaticamente. Para o estado atual, consulte o painel e o resumo diário dos workflows.

- Q4/2026 parcial: 28 publicações Facebook da lista Metricool conciliadas
  com visualizações e visualizadores diretos Meta (15.978 visualizações
  na coleta verificada; valor sujeito a atualização).
- Instagram: 86 posts na lista Metricool e 89 no inventário direto Meta,
  sem coincidência de identificadores; não são somados.
- Testes de virada do ano, precedência e complementação de inventário.
- Backup independente configurado; decriptação e restauração real do banco pendentes. Validação contínua
  das métricas de conta e de stories, seguidores ganhos/perdidos, abandono
  de reels e publicações colaborativas. Não há garantia de cobertura integral
  nem de operação sem dependências externas.

## Recuperação histórica de métricas de conta — 17/12/2026

A seção **Evolução da conta**, no panorama de cada rede, segue ano, trimestre e mês selecionados. O snapshot `historico/data/account-recovery-2024-2026.json` conserva os resultados de Supermetrics e Metricool por fonte, campo e data; não altera a base consolidada de publicações ou o RGI.

| Série recuperada | Cobertura observada |
|---|---|
| Total de seguidores Facebook (Supermetrics) | 730 dias, 17/12/2024–16/12/2026 |
| Visualizações de conteúdo, visualizadores e visualizações da página Facebook (Supermetrics) | 77 dias, 01/10–16/12/2026 |
| Visualizações de conteúdo, alcance e contas engajadas Instagram (Supermetrics) | 77 dias, 01/10–16/12/2026 |
| Novos seguidores Instagram (Supermetrics) | 30 dias, 17/11–16/12/2026 |
| Total de seguidores Instagram (Metricool) | 32 dias, 13/11–15/12/2026 |
| Ganhos e perdas Instagram (Metricool) | 75 dias cada, 01/10–14/12/2026 |
| Ganhos e perdas Facebook (Metricool) | 46 e 52 dias com valor, respectivamente |
| Abandono e tempo médio assistido de reels (Supermetrics) | 13 reels de 88 linhas consultadas, IDs Meta confirmados |

São fotografias parciais, não estimativas de valores faltantes. A série de ganhos Instagram concordou em 28 dias sobrepostos nas duas fontes. O Supermetrics não retornou totais históricos de seguidores Instagram; a observação pontual atual não pode ser replicada em datas antigas. As séries de total Meta, Metricool e Supermetrics não são somadas nem concatenadas para calcular variações. Ganhos e perdas usam Metricool; o saldo usa somente as datas em que ambos foram informados. Alcance e contas engajadas permanecem dados diários preservados, não são somados para simular alcance único trimestral. O campo de visualizações do Instagram `profile_views` é de conteúdo, não visitas ao perfil. A tabela de reels não representa todos os reels nem permite deduzir retenção dos demais.

A Meta direta continua em `dados/contas.json`, com data real de captura. O painel aceita a carga diária complementar `historico/data/metricool-account-YYYY-qN.json` (schema_version 1, source Metricool, start/end/collected_on e records.facebook/instagram, arrays de data civil e campos FBEV17/47/48 ou IGEV01/43/44). Campos ausentes não substituem valores válidos anteriores. Em cada trimestre, a recuperação Supermetrics tem precedência para o total histórico Facebook onde há observações; o total mais recente da Meta é exibido separadamente. A recuperação Supermetrics é pontual, não uma garantia de acesso contínuo. O PDF e o RGI ainda mantêm seus contratos originais; as novas observações não são automaticamente incorporadas aos relatórios formais.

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

- [Auditoria cruzada Meta Graph API, Metricool e Supermetrics — 17/12/2026](docs/AUDITORIA-FONTES-2026-12-17.md).


## Auditoria diária de fontes e acompanhamento de stories — 17/12/2026

- `scripts/audit_sources.py`: somente leitura, compara snapshots disponíveis de feed/reels Graph x Metricool (Instagram por shortcode do permalink e data civil; Facebook por ID e data). Duplicatas ambíguas, datas divergentes e campos ausentes não entram no cálculo. Tolerância descritiva max(1 unidade, 5% da fonte A), não regra de substituição. Também compara séries diárias Supermetrics recuperadas x Metricool, sem somar alcance diário.
- Stories: conciliação por ID, última observação de alcance confirmada da Graph, idade da captura, alcance orgânico Metricool, diferenças e zeros conflitantes por data. Não compara impressões e views, nem trata alcance observado antes de 24 horas como valor final. Teste nos snapshots reais Q4 encontrou 199 IDs comuns, 5 zeros Metricool com Meta positiva. Feed Instagram: 86 links comuns, 85 com mesma data civil; o registro com data divergente é excluído da comparação automática. A auditoria não modifica dados, RGI, Supabase, credenciais nem relatórios.
- Workflow `audit-social-sources.yml` diário às 12h37 de Brasília e manual; somente leitura, resumo do GitHub Actions e artefatos JSON/Markdown por 30 dias. Na primeira semana de cada trimestre audita também o anterior. Não depende de uma assinatura Supermetrics ativa: usa somente a recuperação versionada.
- Workflow de stories: intervalo agendado reduzido de seis para três horas (oito execuções previstas por dia, minuto 17). Mantém o limite por execução de 100 GETs e 5 páginas, a concorrência, o contrato de validação e o histórico append-only. Aumenta chamadas e commits potenciais; monitore quotas, atrasos e duração. GitHub Actions e o endpoint de stories não garantem captura final em 24h; não há cálculo de alcance após expiração.
- CSVs exportados do Meta Business Suite/Insights: manter arquivos originais privados, sem publicar no repositório. Quando recebidos, revisar cabeçalho, rede/tipo de conteúdo, datas/fuso, IDs/links, escopo orgânico/pago, granularidade, unidade e métricas; construir mapeamento explícito conforme o layout real e comparar sem modificar os dados consolidados. Não adivinhar colunas antes de receber amostras.

Execução local: `python -B scripts/audit_sources.py --year 2026 --quarter 4 --format markdown`. Cinco testes específicos aprovados (`python -B -m unittest discover -s tests -p test_audit_sources.py`), além da corrida sobre snapshots reais; testes do coletor stories não puderam rodar localmente por falta de requests. Primeiras execuções agendadas e consumo de cota ainda precisam ser confirmados.
