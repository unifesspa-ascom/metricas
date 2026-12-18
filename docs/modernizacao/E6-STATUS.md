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

## 5. Estado observado em 18/12/2026 (13:xx Brasília)
12 atualizadas, 3 em atenção (atraso), 0 falhas, 0 sem informação:
- **Stories do Instagram (Meta):** a última execução bem-sucedida tinha mais de 6 h; as execuções agendadas têm intervalos de até ~9 h ("captura observada, não garantida"). É atraso, não falha.
- **Stories do Facebook (Metricool) e resumo no Supabase:** última data/sincronização em 16/12. Verificar a etapa 4 da automação externa.
- Fontes históricas e legadas listadas à parte, sem alerta.

## 6. Reversão
Remover `catalogo.json` (ou o workflow) faz o painel voltar ao comportamento anterior; o destino do menu pode voltar a `pronto:false` em `navegacao.js`.
