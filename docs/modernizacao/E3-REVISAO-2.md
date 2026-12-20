# E3 — Visão geral: segunda rodada de revisão e refinamento

Branch `claude/e3-visao-geral` (PR #46). Esta rodada **não** altera coletores, workflows, credenciais, Supabase, dados históricos, fórmulas, a metodologia do RGI nem a frequência de coleta; não implementa a maturação de 30 dias, indicadores novos ou a E4. O Supabase foi consultado **somente em leitura**.

## 1. Alterações realizadas

| Tema | O que mudou |
|---|---|
| Branch | Atualizada com a `main` (PR #45 incluído). Conflitos apenas nos tokens de cache de `rgi.html`, `status.html` e em `tests/test_status_e6.cjs`; resolvidos mantendo `navegacao.js?v=e3-visao-geral` (E3) e `status.js?v=e6-uso-cobertura` / `status.css?v=e6-uso-cobertura` (PR #45). Nenhuma funcionalidade do monitoramento da Graph API, do catálogo, do Status ou das coletas foi tocada. |
| Hierarquia | Título → filtros → **resumo compacto do período** (período, selo de situação, tempo transcorrido, comparação e coletas em duas linhas) → indicadores das duas redes → stories (linha secundária) → gráficos → destaques → "Como ler" recolhível. |
| 1366×768 | Os quatro indicadores de **Facebook e Instagram** ficam visíveis sem rolar (fontes e espaçamentos preservados). Em 1920×1080 também cabe a linha de stories. |
| "Como ler" | Um único bloco `<details>` **fechado**, no fim da página, com atalho "Como ler esta página" no resumo. Seções: origem dos dados, diferenças entre redes, cobertura, seguidores, stories, períodos parciais, n/d, critérios de comparação, destaques, limitações e recorte. A antiga "Metodologia detalhada" foi incorporada. |
| Filtros | Campos com larguras proporcionais (texto integralmente legível em 1366 px); rótulos curtos de comparação por tipo de período (**Trimestre anterior / Mesmo trimestre do ano anterior**, **Mês anterior / Mesmo mês do ano anterior**, **Ano anterior**, **Sem comparação**). O período e as datas aparecem **uma só vez** (no resumo). Regras de URL, sessão e restauração da E2 intactas; valores das opções inalterados. |
| Alinhamento | Facebook e Instagram lado a lado com **linhas de grade compartilhadas (subgrid)**: títulos, cartões equivalentes, stories, cada gráfico, destaques e links ficam na mesma altura, independentemente do tamanho dos textos. |
| Gráficos | Desenhados em **escala 1:1** (largura real do contêiner), eixos e meses em 12 px, valores sobre as barras (≤ 12 pontos), eixo do ano com meses curtos, legenda (n/d, futuro, parcial), um gráfico por linha. Mantidos: `role="img"`, tabela alternativa, n/d ≠ zero, mês futuro "—", barra tracejada para dado parcial, sem ligar períodos sem informação. |
| Linguagem | `FEED_CAROUSEL_ALBUM`→Carrossel, `photo`→Foto (Facebook), `album`→Álbum, `video`→Vídeo, `Reel`→Reel, `FEED_IMAGE`/`IMAGE`→Imagem; código desconhecido **nunca** é exibido. Valores originais permanecem nos arquivos. Destaque sem legenda: "Álbum de 14/12/2026 (legenda indisponível)". |
| Destaques | Por rede, somente feed (informado na tela); mostra a base ("X de Y publicações com valor") e "cobertura parcial"; **não indica destaque** quando menos de 50% das publicações têm o valor (ou há menos de 3 com valor em base ≥ 3). Link para a publicação original e data/formato. |
| Stories | Linha secundária única ("Stories"); com a fonte Supabase indisponível aparece "Fonte de stories indisponível no momento (n/d, não é zero)". |
| Exportar / PDF | Abertos a partir da Visão geral, **o padrão passa a ser "Facebook e Instagram"** (antes herdava a última rede lembrada, o que podia gerar o arquivo de uma rede só sem aviso). Os diálogos mostram "Será exportado: … rede · período · formato · arquivo" / "Será gerado o PDF com: …". Nenhuma regra de geração foi alterada (E7 não antecipada). |
| Cache | `e3-r2` para `app.js`, `visao-geral.js`, `visao-geral.css`, `filtros.css`, `periodos.js`. |

## 2. Comparação visual (antes × depois)

Capturas com dados reais, relógio fixo em 18/12/2026 (`capturas-e3-r2/`):
`antes/` (primeira rodada) e `depois/` (esta rodada), nas mesmas condições. Problemas da primeira rodada, todos tratados: "Como ler" e metodologia ocupando parte significativa da primeira tela; seletores de trimestre e comparação cortados ("4º trimestre · Em anda…", "Período imediatamen…"); período repetido em três blocos; indicadores abaixo da dobra; gráficos com texto encolhido (~7 px) e dois por linha; códigos como `FEED_CAROUSEL_ALBUM`.

## 3. Diagnóstico dos stories (2026 T4)

**Causa:** *ambiente de captura*, não a interface nem a fonte. Na captura da primeira rodada o Supabase foi interceptado com resposta vazia (`[]`) para tornar os testes determinísticos; sem resumos de stories, o Instagram mostrava n/d e o Facebook (que só exibe a linha quando há stories observados) não mostrava a linha. Com a rede real (somente leitura) a Visão geral carrega ambas as fontes. A paridade entre as duas páginas da primeira rodada era verdadeira, mas ambas deixavam de carregar uma fonte existente — por isso foi criado um teste com Supabase **simulado com dados** (Visão geral × página da rede) e o texto de fonte indisponível.

Conciliação (2026 T4; consulta de 18/12/2026; Supabase somente leitura):

| Fonte | Instagram: stories | Instagram: visualizações | Facebook: stories | Observação |
|---|---|---|---|---|
| **Visão geral** (dados reais) | 219 | 283.067 (parcial 210/219) | 218 | n/d nas visualizações do Facebook (a fonte não as traz) |
| **Página do Instagram / Facebook** (cartões "Nos stories", "Visualizações · stories") | 219 | 283.067 | 218 | idêntico à Visão geral |
| **Supabase** `metricas_stories_resumos` 2026 T4 (sync 17/12 11:43 UTC) | 219 (IDs únicos 219; 11/11 a 16/12) | soma 283.067 em 210 stories com valor; 9 sem valor | — | base das duas páginas |
| **Supabase** `metricas_facebook_stories_resumos` 2026 T4 (sync 16/12) | — | — | 218 (IDs únicos 218; 01/10 a 15/12) | sem visualizações/IDs originais (Metricool) |
| **Inventário Meta** `dados/stories.json` (coletor, 18/12) | 220 | — | — | 216 em comum com o Supabase + 4 stories de 17–18/12 posteriores ao último sync (+4; entram no próximo sync) |
| **Metricool** `metricool-stories-2026-q4.json` (18/12) | 215 | impressões 297.282 (outra métrica) | — | 212 em comum com a Meta; 3 só no Metricool |
| **Metricool** `metricool-facebook-stories-2026-q4.json` | — | — | 218 (out 49, nov 91, dez 78) | = Supabase |

Justificativas: (a) o Supabase é a **união por ID** Meta ∪ Metricool no momento do sync: 216 em comum com o inventário Meta + 3 só do Metricool = 219; nenhum story do Supabase fica fora de Meta ∪ Metricool; (b) Meta tem 4 stories mais recentes que o último sync (17/12 11:43 UTC) — entrarão no próximo sync, não é erro; (c) as impressões do Metricool (297.282) **não** são as visualizações da Meta (283.067) e **não** são somadas: a precedência existente (Meta com Metricool de complemento, deduplicação por ID) é mantida e conferida (219 IDs únicos, 0 duplicados); (d) as 9 visualizações ausentes aparecem como "parcial 210/219", nunca zero. Nenhuma tabela, linha ou regra foi alterada.

## 4. Diagnóstico das lacunas mensais

Contagem de publicações do **feed** por mês, nas fontes (2025–2026):

| Período | Facebook (consolidado) | Facebook (Metricool T4) | Facebook (inventário Meta) | Instagram |
|---|---|---|---|---|
| 2025-01…12 | 48, 55, 50, 29, 37, 41, 18, 43, 52, 77, 55, 22 | — | — | 38 … 139 (todos os meses) |
| 2026-01…09 | 21, 9, 30, 33, 16, 35, 5, 10, 30 | — | set 7 | todos os meses |
| 2026-10 | 18 | 18 | 18 | 43 |
| **2026-11** | **0** | **0** | **0** | 22 |
| 2026-12 | 13 | 13 | 13 | 24 |

* **Novembro de 2026 no Facebook é n/d porque não existe nenhum registro em nenhuma fonte** (consolidado, Metricool, Supermetrics e inventário Meta — inclusive em todas as versões históricas de `dados/posts.json`, nenhuma teve post de nov/26). Não há falha de carregamento (todos os arquivos respondem 200) nem incompatibilidade entre fontes: Instagram, na mesma data, tem 22 publicações em novembro. A interface faz o que deve: n/d, sem preencher nem ligar (a tabela do gráfico informa "sem dados").
* Não há outras lacunas mensais: 2025 e 2026 (jan–dez disponíveis) têm valores em todos os meses nas duas redes. Meses baixos (fev/26 = 9, jul/26 = 5 no Facebook) são valores informados, não lacunas.
* **Fora do escopo da E3, a documentar separadamente (aguarda sua autorização):** a ausência de publicações do Facebook em nov/26 nas três origens (inventário da Meta Graph API e exportação do Metricool) indica que o problema, se existir, está na coleta/automação externa (ou que a página realmente não publicou no feed nesse mês). Nada foi alterado.

## 5. Paridade dos indicadores

Teste de navegador comparando Visão geral × página de cada rede para anual, trimestral, mensal, parcial e sem dados (publicações, visualizações, interações, seguidores, stories) — **mantido sem enfraquecer** — e novo teste com Supabase simulado (stories 3/200 no Instagram, 2/n/d no Facebook, incluindo zero legítimo).

## 6. Testes

Resultado final (sem testes ignorados, com axe e Montserrat instalados): Python 278 OK; Node 328 aprovados; navegador 162 aprovados (filtros 29, navegacao 11, painel 14, restauracao 11, rgi-acessibilidade 3, shell 41, status 15, visao-geral 23, visao-geral-r2 15). Novos: Node (rótulos de formato, destaque sem título, cobertura mínima de destaques, stories indisponíveis, gráfico com zero/n/d/futuro/parcial, "Como ler", rótulos de comparação); navegador `tests/browser/visao-geral-r2.browser.cjs` (stories com fonte simulada, Supabase indisponível, 1366×768 sem rolagem e alinhamento, 1920×1080, ordem da página, filtros legíveis, restauração pela URL, comparação bloqueada em período parcial, gráficos em 1366/768/390, sem códigos internos, período sem registros, fonte do Facebook indisponível, catálogo ausente/inválido/vencido, diálogos de exportação/relatório, integração com o consumo da Graph API).

Alterações **intencionais** em testes antigos (nenhum foi enfraquecido): rótulos de comparação (`test_filtros_e2.cjs`); tokens de cache `e3-r2` (`test_filtros_e2.cjs`, `test_shell_e1.cjs`, `test_visao_geral_integracao.cjs`); "Metodologia detalhada" → bloco único "Como ler" (`test_visao_geral_e3.cjs`, `visao-geral.browser.cjs`: 3 testes); título de stories e texto de destaque n/d; faixa "Situação das coletas" → "Coletas:" com o mesmo `aria-label`.

## 7. Compatibilidade com o PR #45

`status.js`, `status.css`, `status-config.json`, `catalogo.json` e os testes do monitoramento não foram modificados; a faixa de coletas da Visão geral reaproveita `STATUS.classificarTodas` e **não é alterada** por `uso_api` (teste com consumo crítico no catálogo); a página Status continua exibindo o consumo, a cobertura e a atualidade.

## 8. Limitações remanescentes

* Nov/26 do Facebook sem registros nas fontes (item 4).
* Visualizações de stories do Facebook: n/d (a fonte Metricool não as traz).
* Metade dos recursos de layout usa `subgrid` (Chromium ≥ 117, Firefox ≥ 71, Safari ≥ 16); em navegadores sem suporte as redes continuam lado a lado, apenas sem o alinhamento linha a linha.
* Em celular, a barra de filtros abre expandida (comportamento da E2).
