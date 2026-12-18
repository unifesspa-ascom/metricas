# E2 — Filtros e comparações

Estado: implementada na branch `claude/e2-filtros`, **aguardando revisão**. Nada foi publicado em produção.
Escopo: barra de filtros unificada, regras de comparação entre períodos, URL compartilhável. Não altera dados históricos,
coletores, rotinas automáticas, Supabase, metodologia do RGI, fórmulas dos indicadores nem a identidade visual da E1.

## 1. O que mudou

| Item | Onde |
|---|---|
| Módulo puro de períodos, regras de bloqueio, variação e URL | `historico/interface/periodos.js` (`globalThis.PERIODOS`) |
| Barra de filtros (HTML) | `index.html` (`#filter-bar`) |
| Estilo da barra e do painel de comparação | `historico/interface/filtros.css` |
| Integração (estado, URL, painel, diálogos) | `historico/interface/app.js` |
| Testes | `tests/test_periodos.cjs`, `tests/test_filtros_e2.cjs`, `tests/browser/filtros.browser.cjs` |

Cache: `periodos.js`, `filtros.css` e `app.js` usam `?v=e2-filtros`.

## 2. Barra de filtros

Ano · Tipo de período (Trimestral, Mensal, Anual) · Trimestre · Mês · Formato · Comparar com · Limpar filtros.

* Só aparecem os controles pertinentes: *Trimestre* some no tipo anual; *Mês* só no tipo mensal; *Formato* só quando a rede
  tem formatos no recorte.
* **Rede** continua sendo escolhida pelo menu lateral (E1) e pelas abas Facebook/Instagram; repetir a escolha na barra seria
  redundante. A rede entra normalmente na URL (`rede=`) e no resumo do período.
* No celular (≤ 850 px) a barra recolhe por um botão com `aria-expanded`; o resumo do período segue visível recolhido.
* O texto *Período selecionado* mostra rótulo e datas do calendário, rede, formato, comparação, última coleta e o intervalo
  de publicações efetivamente observado. Em período em andamento mostra também os dias decorridos (calendário) — rotulados
  como “não indica cobertura dos dados”.
* O recorte 2025+ vale em todos os controles: 2024 nunca é listado nem aceito pela URL; anos futuros entram sozinhos.
* Trocar Facebook ↔ Instagram preserva ano, tipo, trimestre, mês e comparação; o formato é mantido quando existe na outra
  rede e, se não existir, é desmarcado com aviso explícito (não há seleção incompatível silenciosa).

### URL compartilhável e persistência

`?ano=2026&tipo=mes&tri=3&mes=8&rede=instagram&formato=reel&comparar=anterior`

* `ano`, `tipo` (`ano`/`trimestre`/`mes`), `tri`, `mes`, `rede`, `formato`, `comparar` (`anterior`/`ano-anterior`).
* URLs antigas continuam válidas (`?rede=instagram`, `year`/`quarter`); valores inválidos, 2024 e parâmetros desconhecidos
  são ignorados (nunca viram filtro).
* A URL é atualizada com `history.replaceState` (sem recarregar a página nem poluir o histórico).
* Ao voltar de outra página (ex.: RGI), período, tipo, formato e comparação voltam da `sessionStorage` da aba.
* **Rede:** a última rede é restaurada quando o link não traz escolha explícita (`index.html` puro). Os links do menu
  são explícitos (`?rede=facebook`, `?rede=instagram`) e prevalecem. Links compartilhados com filtros e sem `rede`
  abrem o Facebook, independentemente da sessão de quem abre. Parâmetros explícitos da URL sempre vencem a sessão.
* **Formato ↔ escopo:** o formato Story passa a restaurar também o escopo “stories” do Instagram (cartões de Respostas,
  navegação etc.); um único ponto (`setFormat`) define ambos na seleção, na troca de rede, no “Limpar” e na URL.
* O recolhimento dos filtros no celular é lembrado durante a sessão (`metricas:filtros-recolhido`).
* Limitação: métrica do gráfico/ranking escolhida nos menus internos dos blocos não faz parte da URL.

## 3. Matriz de regras de comparação

Modos: **Sem comparação**, **Período imediatamente anterior**, **Mesmo período do ano anterior**.

| # | Situação | Resultado | Código |
|---|---|---|---|
| 1 | Sem comparação selecionada | Nenhum painel novo; página idêntica à E1 | `sem-comparacao` |
| 2 | Período selecionado ainda não começou | Bloqueada | `atual-futuro` |
| 3 | Período selecionado em andamento (qualquer tipo) | Bloqueada; mostra valores parciais, datas observadas, dias decorridos e cobertura | `atual-em-andamento` |
| 4 | Período selecionado sem registros | Bloqueada | `atual-sem-dados` |
| 5 | Período selecionado/base com trimestres ausentes (anual) | Bloqueada | `atual-incompleto` / `base-incompleta` |
| 6 | Base anterior a 2025 (2025 T1 × “anterior”, 2025 × 2024, jan/2025 × dez/2024 …) | Bloqueada; **2024 não é nomeado nem consultado** | `base-antes-do-recorte` |
| 7 | Base sem dados | Bloqueada | `base-sem-dados` |
| 8 | Ambos completos, com dados e dentro do recorte | Calculada | `ok` |
| 9 | Fonte/metodologia diferente entre os períodos (planilha × Metricool × inventário Meta alternativo; stories observados × não observados, quando o indicador depende deles) | Valores exibidos, variação **indisponível** (“fonte diferente”) | estado `fonte` |
| 10 | Recorte parcial “equivalente” (ex.: T4 até 16/12 × T3 até 16/09) | **Não implementado** — depende de metodologia a aprovar (seção 5) | — |

Exemplos aceitos: 2026 T3 × 2026 T2; 2026 T3 × 2025 T3; mar/2026 × fev/2026; mar/2026 × mar/2025; 2026 × 2025 (somente a
partir de 2027-01-01, com todos os trimestres consolidados). Virada de trimestre e de ano: T1 → T4 do ano anterior;
jan → dez do ano anterior. Anos bissextos e meses de 28/29/30/31 dias são tratados pelo calendário civil.

## 4. Matriz de cálculo da variação

`variação % = ((atual − anterior) ÷ anterior) × 100`, **somente** quando a base é positiva e todos os valores dos dois
períodos estão informados.

| Caso | Diferença absoluta | Variação % | Texto |
|---|---|---|---|
| base > 0, cobertura completa | sim | sim | `+12,3%` / `−5,0%` |
| base = 0 e atual = 0 | 0 | — | “Sem variação” |
| base = 0 e atual > 0 | sim | — | “n/d · base igual a zero” |
| valor negativo em algum lado | sim | — | “n/d · valor negativo” |
| n/d em algum período | — | — | “n/d · dado indisponível” (n/d ≠ 0) |
| cobertura incompleta (publicações sem valor) | — | — | “n/d · cobertura incompleta” |
| fonte/metodologia diferente | — | — | “n/d · fonte diferente” |
| indicador já em % (nenhum hoje) | pontos percentuais | nunca % | `pp` (função pronta, sem uso nesta etapa) |

Nunca aparecem `Infinity`, `NaN` ou crescimento artificial. Aumentos e quedas **não** são classificados como bons ou ruins.

### Confiabilidade

* Soma-se apenas contagem por publicação (`metricKeys()` do painel): não entram seguidores, alcance único, nem soma de métricas
  entre redes (a página sempre mostra uma rede). No Instagram “todas as postagens” o painel separa **Feed** e **Stories**.
* Facebook com stories observados: métricas de desempenho usam só feed/reels (como os cartões); “Postagens” inclui stories e,
  por isso, só é comparada entre períodos com a mesma cobertura de stories.
* A coluna *Cobertura dos valores* mostra “N de M registros com valor informado”: são os registros **disponíveis** na base.
  Isso **não comprova** que todas as publicações do período foram coletadas (a completude do inventário não é verificada).
  O painel mantém quatro informações distintas: **tempo transcorrido** (calendário), **cobertura dos valores**,
  **completude do inventário** (“não verificada”) e **disponibilidade da fonte** (planilha, Metricool com data da coleta,
  inventário alternativo Meta).
* Os indicadores desta página que não respondem a *Tipo/Trimestre/Mês* têm escopo explicado ou ficam ocultos: no tipo anual
  as seções por trimestre (Análise estratégica, Evolução da conta, Perfil do público) ficam ocultas e o “Comparativo
  histórico” por trimestre não é exibido.

## 5. Proposta para aprovação institucional (NÃO implementada)

**Comparação com recorte parcial equivalente** (ex.: 1º–78º dia do T4/2026 × 1º–78º dia do T4/2025):

1. Só entre períodos com a mesma extensão em dias e coleta comprovadamente contínua dos dois lados no intervalo.
2. Dados por **data de publicação** com cobertura de valores = 100 % nas duas janelas; caso contrário, bloqueio.
3. Métricas cumulativas por publicação (visualizações, curtidas) são lidas na data da coleta, não na data da janela: a
   comparação equivalente só é honesta se o valor de cada publicação foi observado com a mesma idade. **Pendente de definição.**
4. Rotular como “recorte equivalente (dd/mm–dd/mm)” em todo o painel, relatório e exportação.

Sem essa aprovação, o painel mantém o bloqueio padrão.

## 6. Decisões institucionais (revisão do PR #40)

1. Comparações de períodos parciais equivalentes: **não implementadas** nesta etapa.
2. Seletor de rede **não** duplicado na barra.
3. Estado recolhido dos filtros no celular: memorizado durante a sessão.
4. Última rede restaurada ao retornar ao painel, salvo escolha explícita no link; parâmetros explícitos da URL têm prioridade.
5. Recorte institucional desde 2025 mantido.
6. Filtro de formato no PDF: fica para a E7; o diálogo informa que o PDF abrange todos os formatos da rede. O diálogo
   de relatório abre com a rede do painel (Facebook ou Instagram) e permite escolher ambas.

## 7. Limitações conhecidas

* Cobertura = valores informados nas publicações carregadas; o painel não sabe se o inventário de um mês está completo
  (ex.: fev/2026 no Facebook tem 9 publicações, de 09/02 a 27/02 — é o que a base contém; o painel declara “Inventário: completude não verificada”).
* `Atualização dos dados`: a data exibida é a da última coleta do trimestre quando existe no manifesto; trimestres da
  planilha histórica não têm essa data (“n/d”, como já ocorria).
* Relatório em PDF: o modelo visual não foi alterado; ele herda tipo, ano, trimestre, mês e rede do painel.
* Navegação pelo histórico do navegador (voltar/avançar) não percorre estados de filtro: a URL é atualizada sem novas entradas.

## 8. Reversão

Reverter o commit da E2 restaura `index.html` e `app.js` da E1; `periodos.js` e `filtros.css` não são usados por nenhuma
outra página.
