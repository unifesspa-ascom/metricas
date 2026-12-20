# E3 — Visão geral executiva

Estado: implementada na branch `claude/e3-visao-geral`; **sem merge e sem publicação** até autorização expressa.

## O que foi entregue
- Página inicial padrão do painel (`index.html` sem parâmetros) e **primeiro item do menu em todas as páginas** (index, RGI, Status).
- Por rede (Facebook, Instagram), quatro cartões: **Seguidores, Publicações, Visualizações, Interações**; stories em linha secundária e separada; dois gráficos mensais (ou diários no tipo mensal) acessíveis; destaques do período; faixa de status das coletas com link para *Status das coletas*.
- Texto “Como ler” (D7, literal) e metodologia detalhada em `<details>`.
- Arquitetura: módulo puro `historico/interface/visao-geral.js` (`montarModelo` + `html`, sem DOM, rede ou relógio), `visao-geral.css`, integração mínima em `app.js` (vista `geral`, `renderHome`). Nenhum dado histórico, coletor, workflow, Supabase ou RGI foi alterado.

## Decisões institucionais
- **D1** `index.html` sem parâmetros abre a Visão geral, mesmo com rede lembrada na sessão. Preservados: `?rede=`, links com filtros e sem rede (= Facebook, como antes), `#strategic-analysis`, `?acao=relatorios`, filtros E2. A Visão geral usa `?vista=visao-geral` + filtros; “Sem comparação” é gravada como `comparar=nenhuma`.
- **D2** Redes e métricas de naturezas distintas nunca são somadas; alcance não é exibido. **Seguidores** = último valor observado dentro do período, com data de referência; sem observação = n/d (o número atual nunca preenche períodos antigos). Fonte: histórico (Supermetrics/Metricool) e, na falta, leitura direta Meta, sempre rotulada (`accounts.js`, mesma regra da seção “Evolução da conta”).
- **D3** Maturação desativada: `MATURACAO_DIAS = null` (documentada para calibração futura). Períodos em andamento e dados parciais continuam identificados.
- **D4** Comparação padrão = período imediatamente anterior, apenas se ambos encerrados e comparáveis (`PERIODOS.resolverComparacao`); “Sem comparação” e “ano anterior” respeitados; períodos parciais, sem base ou com mudança de fonte: sem percentual, com motivo. Corte ≥ 2025 mantido. Seguidores não têm variação nesta etapa.
- **D5** Sem “interações por mil visualizações” nem fórmulas novas.
- **D6** Ícone + nome + filete superior de 3 px (Facebook `#4975bd`, Instagram `#126c4b`); padrão visual E1.
- **D7** Texto “Como ler” literal.

## Paridade numérica
Os cálculos usam as mesmas funções da página de cada rede (`selectRecords`, `filterContent`, `metricSum`, `metricValue`). Publicações/Visualizações/Interações = feed (Facebook: não-stories; Instagram: grupo `instagram-posts`); stories = linha separada.
- Unitário: `tests/test_visao_geral_e3.cjs` (anual, trimestral, mensal, parcial, sem dados, sem fonte; zero × n/d; comparação; falha de fonte).
- Navegador: `tests/browser/visao-geral.browser.cjs` compara, para 7 períodos reais (2025 anual, 2025 T1, 2026 T3, ago/2026, 2026 T4, dez/2026, 2026 anual) e as duas redes, os valores da Visão geral com os cartões, o gráfico de Interações e os cartões de seguidores das páginas das redes.

## Testes alterados de forma intencional
Menu agora tem 7 destinos com Visão geral primeiro; página inicial sem parâmetros é a Visão geral; tokens de cache `e3-visao-geral` (app.js, navegacao.js, accounts.js, visao-geral.*); URLs de testes que assumiam Facebook como padrão passaram a usar `?rede=facebook`; testes frágeis de `status`/`navegacao` receberam as mesmas esperas estáveis já revisadas nos PRs #44/#45.

## Limitações e pendências
- Seguidores sem variação; Instagram só tem série de seguidores desde 2026-11-17 (antes: n/d).
- Gráficos de destaque usam o feed; stories só em linha resumida.
- Período em andamento nunca é comparado (metodologia de recorte equivalente não aprovada).
- Atualização da coleta de cada fonte é a do E6; a página mostra o resumo, não substitui o Status.
- Capturas reais em `docs/modernizacao/capturas-e3/` (1920/1366/768/390: período encerrado, em andamento, informação indisponível, fonte Instagram em falha).
