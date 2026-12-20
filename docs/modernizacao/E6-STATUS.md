# E6 — Status das coletas e catálogo de fontes

Data-base: 18/12/2026. Página: `status.html` (menu **Sistema → Status das coletas**, com contador de alertas).
Nada foi alterado em coletores, dados, banco, credenciais, automação externa ou metodologia do RGI.

## 1. O que a etapa entrega

| Item | Arquivo |
|---|---|
| Página de status e contador do menu | `status.html`, `historico/interface/status.js`, `status.css` |
| Configuração central (limites, fontes, textos, ações) | `historico/interface/status-config.json` |
| Catálogo (inventário + evidências) | `historico/data/catalogo.json` (gerado) |
| Gerador do catálogo | `scripts/gerar_catalogo.py` |
| Workflow dedicado | `.github/workflows/catalogo.yml` (novo) |
| Uso do catálogo no painel (fim dos 404 esperados) | `historico/interface/catalogo.js`; `app.js` e `strategy.js` consultam o catálogo |

Mudanças em arquivos existentes: `navegacao.js` (destino liberado), `app.js` e `strategy.js` (consulta ao catálogo, com reserva), `index.html` e `rgi.html` (novos scripts e token de cache `e6-status`). Testes antigos ajustados só por mudanças intencionais: destino "Status das coletas" agora visível e tokens de cache.

## 2. Inventário e identificação das fontes

Cada fonte mostra: **origem dos dados**, **mecanismo de coleta**, **mecanismo de armazenamento**, **mecanismo de atualização**, **frequência esperada** e **última atualização comprovada**. Identificações: *Meta Graph API — GitHub Actions*; *Metricool — Automação externa*; *Supabase — Sincronização externa*; *Planilha institucional — Importação manual*; *Supermetrics — Suplemento histórico*. Nenhum identificador privado da automação externa é exposto.

### Automação externa (Metricool), 08h (Brasília), oito etapas
1 público e horários → `metricool-audience.json` · 2 publicações → `metricool-publicacoes-AAAA-qT.json` · 3 stories do Instagram → `metricool-stories-…` + Supabase `metricas_stories_resumos` · 4 stories do Facebook → `metricool-facebook-stories-…` + Supabase `metricas_facebook_stories_resumos` · 5 RGI → Supabase `metricas_rgi_resumos` · 6 seguidores → `metricool-account-…` · 7 colaborações → `metricool-collabs-…` · 8 estratégia e demografia → `metricool-strategy-…`, `metricool-demographics-AAAA-MM.json`.

**Limitação explícita:** não há acesso aos registros de execução dessa automação. A programação existe, mas isso **não comprova** o sucesso de cada execução; o status usa só as datas dos arquivos e das sincronizações. O texto aparece na página e em cada fonte externa.

## 3. Regras de classificação

| Cor | Estado | Quando |
|---|---|---|
| VERDE | Atualizada | dentro do limite |
| AMARELO | Atenção: atraso / atraso crítico / coleta parcial | passou do limite, ou a coleta registrou resultado parcial |
| VERMELHO | Falha confirmada | última execução **concluída** do workflow terminou em falha sem sucesso posterior, ou arquivo ilegível |
| CINZA | Sem informação suficiente | sem data, sem catálogo, Supabase não consultado, arquivo do período corrente ainda não gerado, workflow desativado |

**Limites (central em `status-config.json`)** — fontes diárias (Metricool, Supabase, Meta diária e auditoria cruzada): até 36 h atualizada; de 36 a 72 h atenção (atraso); acima de 72 h atenção com atraso crítico. Stories do Instagram pela Meta (3 h): até 6 h; 6–12 h; acima de 12 h. Fuso: America/Sao_Paulo.

Princípios (todos testados):
- Atraso isolado **não** é falha. Execução cancelada ou ignorada **não** é falha; só vale a última execução **conclusiva**. Um sucesso posterior resolve o alerta anterior.
- Fonte só com data (sem horário): mede-se pela melhor hipótese (fim do dia em Brasília). Nunca se inventa horário nem se alerta de forma prematura.
- Não se exige registro não vazio: zero registros pode ser legítimo (nota "ausência legítima").
- Período em andamento (ex.: T4) não é atraso nem coleta incompleta: nota informativa, sem alerta permanente.
- A **completude do inventário continua não verificada**; o status mede atualização, não prova que todas as publicações foram coletadas.
- Falha: o painel mantém os últimos dados válidos; a página mostra a data deles e a ação recomendada. Nenhum dado válido é trocado por zero ou N/D.
- Fontes históricas, legadas, diagnósticos e a rotina desativada (`backfill-posts`) ficam em seção própria, **fora** dos cartões de contagem e do contador do menu; a rotina desativada não gera alerta.

## 4. Catálogo (`catalogo.json`)

Conteúdo: `arquivos` (nome, caminho, tamanho, validade do JSON, nº de registros, data de coleta lida do próprio arquivo e sua precisão, período, relatório da coleta de stories), `ausentes_esperados`, `execucoes` (por workflow: estado, última execução, última conclusiva, último sucesso — só conclusão, evento e horários) e `supabase` (linhas e última sincronização por tabela, leitura anônima igual à do painel).

- Não depende da data de commits e identifica separadamente os metadados de cada fonte.
- É regerado também quando uma coleta falha e nenhum dado muda (gatilhos: push de dados, fim das execuções dos coletores via `workflow_run`, a cada 3 h e manual).
- **Sem ciclos de commit:** só grava quando o conteúdo muda além dos carimbos de geração; o push exclui o próprio catálogo; commits com `GITHUB_TOKEN` não disparam outros workflows; permissões mínimas (`contents: write`, `actions: read`); apenas `historico/data/catalogo.json` é adicionado.
- Não expõe segredos, tokens, URLs de logs nem identificadores internos (teste automatizado).
- Se uma evidência (GitHub/Supabase) falhar, preserva a anterior marcada como indisponível, sem inventar.

### Efeito no painel
O painel só pede os arquivos **opcionais** que constam do catálogo (publicações, estratégia, colaborações e demografia por período; suplemento). Os 404 esperados (`metricool-demographics-2026-10/11.json`) deixam de ocorrer. Reservas: catálogo ausente, inválido, de outra versão ou com mais de 72 h → o painel pede tudo, como antes; períodos corrente e futuros sempre são pedidos (o arquivo pode ter sido gerado há instantes). Janela residual: logo após um novo arquivo ser publicado, o catálogo é regerado em poucos minutos.

## 5. Ajustes da revisão independente (PR #41)

### 5.1 Catálogo vencido ou indisponível
O catálogo vale 72 h (`status-config.json › catalogo.validade_horas`). Passado esse prazo — ou se o arquivo faltar/estiver corrompido — o problema é do **monitoramento**, não das fontes:
- um único **alerta geral** ("Monitoramento desatualizado/indisponível") aparece na página e no menu (selo "!", com texto acessível);
- as fontes que dependem exclusivamente da evidência vencida viram **"Sem informação atual"** (cinza), preservando a **última informação conhecida com a data**;
- nenhuma fonte vira atrasada ou com falha por causa disso e o contador **não** soma 15 alertas;
- blocos parciais: se só a consulta ao GitHub (ou ao Supabase) está vencida, só as fontes que dependem dela ficam sem informação atual; uma consulta que falhou há pouco usa a última evidência conhecida;
- quando o catálogo volta a ser gerado, o alerta some sozinho.

### 5.2 Integridade dos arquivos (vale para todas as fontes que dependem de arquivo, inclusive as ligadas a workflow)
O gerador valida cada arquivo e grava `estrutura` no catálogo; a classificação aplica estas verificações **antes** de considerar o sucesso do workflow:
arquivo obrigatório presente; JSON válido; estrutura mínima (chaves e tipos, 11 esquemas em `status-config.json › esquemas`); metadado obrigatório (data de coleta); compatibilidade do conteúdo (origem declarada, período interno × nome do arquivo, versão do esquema); evidência de coleta parcial. Falha de integridade → **vermelho** com o motivo em linguagem simples ("workflow concluído com sucesso não oculta esse problema"). Resultado vazio com estrutura íntegra continua legítimo; vazio com estrutura quebrada não ganha essa nota. Ao corrigir o arquivo, a fonte volta a verde sem intervenção.

### 5.3 Publicação do catálogo
- **Evidência:** dos 19 commits de `github-actions[bot]` em `main` desde 20/11/2026, **todos** têm uma execução de `pages-build-deployment` para o mesmo SHA (18 concluídas, 1 cancelada por ter sido substituída por um commit mais novo). O site publicado reflete a `main`. Portanto commits com o `GITHUB_TOKEN` padrão **atualizam** o GitHub Pages neste repositório (a API de configuração do Pages não é acessível a partir da sessão; a conclusão vem da observação das execuções).
- **Estratégia:** `catalogo.yml` usa só `github.token` (sem PAT, sem credencial administrativa, sem `secrets.*`); só grava o catálogo quando o conteúdo muda; o push exclui o próprio catálogo e commits do token não disparam outros workflows (sem ciclo); fila `concurrency: catalogo` sem cancelar (rajadas viram uma geração); `pull --rebase` com tentativas evita conflitos; builds extras do Pages ≈ um por execução de coletor (≤ ~10/dia).
- **Conferência:** após publicar, `scripts/verificar_publicacao.py` consulta o catálogo servido pelo site e compara `gerado_em`; se o site ainda não acompanha, emite `::warning::` e **não** falha (o painel continua funcionando e a próxima geração tenta de novo).
- Fora do GitHub (não verificável aqui): a configuração do Pages (origem = branch `main`) deve ser mantida; se mudar para publicação por workflow, o commit do bot passa a precisar de um gatilho explícito.

### 5.4 Filtros, cartões e matriz histórica
Cartões de resumo são botões (`aria-pressed`) que filtram as fontes; filtros por rede social, origem e situação, combináveis, com estado na URL (`?rede=&origem=&situacao=`), contador "N de 15" e limpeza. A **matriz de cobertura** (desde 2025 T1) mostra por fonte e trimestre: *coberto* (há arquivo/registro), *vazio* (arquivo existe com zero registros — legítimo) ou *sem arquivo* (nenhuma evidência; **não** prova falha nem ausência de atividade). Só usa arquivos reais do repositório e períodos do Supabase; o período em andamento é identificado.

### 5.5 Histórico de ocorrências — o que existe e o que não existe
- **Existe (evidência real):** para as rotinas do GitHub Actions, as falhas/cancelamentos dos últimos 30 dias e a cadência observada (execuções agendadas, intervalo mediano/máximo).
- **Não existe:** histórico de execuções da automação externa (Metricool) e das sincronizações do Supabase — não há logs acessíveis. A página declara essa limitação; nada é inventado.
- **Proposta futura:** persistir um arquivo próprio e somente-acréscimo (por exemplo `historico/data/catalogo-historico.json`) com uma linha por geração do catálogo (data, estado por fonte). Exigiria um commit extra por geração e uma regra de poda; foi deixado fora do E6 para não ampliar a superfície. A automação externa poderia gravar um carimbo de execução (decisão do responsável por ela).

## 6. Estado observado em 18/12/2026
12 atualizadas, 3 em atenção (atraso), 0 falhas, 0 sem informação. Detalhes e causas em `E6-DIAGNOSTICO-STORIES.md`:
- Stories Meta: atraso causado pelo agendador do GitHub (execuções agendadas descartadas/atrasadas), sem falhas.
- Stories do Facebook (Metricool e Supabase): congelados no snapshot de 16/12, concordando entre si.

## 7. Reversão
Remover `catalogo.json` (ou o workflow) faz o painel voltar ao comportamento anterior; o destino do menu pode voltar a `pronto:false` em `navegacao.js`.

## Completude da coleta (contas Meta)

A data de um arquivo mede **atualidade**; não prova que as métricas esperadas foram obtidas. Para `dados/contas.json`, o
catálogo (`gerar_catalogo.py`, campo `coleta`) passa a trazer a completude da última observação:

- `status`: `complete`, `partial` (parte dos Insights) ou `no_data_available` (nenhum Insight, por exemplo só seguidores);
- por rede: itens observados × esperados (seguidores + Insights) e, por motivo, os nomes das métricas ausentes;
- motivos: `no_data_available`, `unsupported_metric`, `insufficient_permission`, `validation_error`, `communication_failure`
  (gravados pelo coletor) e `sem_registro` (observações anteriores ao registro de cobertura; a completude é derivada).

Qualquer `status` diferente de `complete` exibe “Atenção: coleta parcial” (amarelo) com **problema**, **impacto** e
**ação recomendada**; atraso continua prevalecendo como nível e a nota de completude acompanha. Ausência nunca vira zero.
Fontes sem o campo `coleta` não mudam. Os textos ficam em `PROBLEMA_TEXTO` (`historico/interface/status.js`).
