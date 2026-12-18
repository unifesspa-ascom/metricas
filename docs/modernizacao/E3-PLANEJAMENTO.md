# E3 — Visão geral executiva: planejamento detalhado

Estado: **somente planejamento** (autorizado em 18/12/2026). Nenhuma implementação, nenhum arquivo de código, dado, workflow, Supabase ou automação foi alterado. A E3 **não depende** do PR #44 (cron horário) nem do experimento de 7 dias.
Referências: `PLANEJAMENTO.md` (§3, §4, §11, §20, §22), `E1-SHELL.md`, `E2-FILTROS.md`, `E6-STATUS.md`.

## 1. Decisões anteriores preservadas (invariantes da E3)
| Invariante | Como a E3 a respeita |
|---|---|
| Recorte institucional ≥ 2025-01-01; 2024 intacto e nunca listado | usa `applyTemporalCut`/`PERIODOS` existentes; nenhum ano < 2025 aparece; anos futuros entram sozinhos |
| "n/d ≠ zero" e cobertura n/N | todo cartão distingue valor, n/d e cobertura parcial; nenhum zero inventado |
| Redes **nunca somadas**; alcance não somável | cartões separados por rede; sem total "Facebook + Instagram"; sem alcance na Visão geral |
| Período em andamento = "parcial", comparação bloqueada | regras do E2 (`resolverComparacao`) reutilizadas, não reimplementadas |
| Selo "em maturação": critério de 30 dias **não oficial** | ver §6; aparece apenas como informação provisória, **sem alterar números**, e só se você aprovar a exibição |
| Nenhuma fórmula nova sem autorização específica | **não** inclui "interações por mil visualizações"; só indicadores já existentes (`metricSum`/`metricValue`) |
| RGI, Supabase, coletores, workflows, automação externa e legados (`painel-anterior.html`, `metricas.json`) | não tocados; E3 só lê arquivos já publicados |
| Menos ruído; identificação discreta por rede; avaliar bordas superiores coloridas | §4 |
| Acessibilidade (axe 0 violações, WCAG 2.2 AA), mobile 390 px, tema claro | §9 |
| Stories: união por ID Meta × Metricool, sem somar métricas duplicadas | a Visão geral consome o mesmo compilado que a página do Instagram |

## 2. Pergunta que a página responde
"**Como estamos no período escolhido, em cada rede, e posso confiar nesses números?**" — em uma tela, sem rolagem longa: situação por rede (seguidores, publicações, visualizações, interações), tendência mensal, destaque do período e situação das coletas. Detalhes ficam nas páginas de cada rede (E4).

## 3. Escopo
**Dentro:** vista "Visão geral" com filtros do E2 (ano, tipo, trimestre/mês, comparar com); cartões por rede; evolução mensal por rede; destaque por rede; faixa de status das coletas; avisos de cobertura/parcial/maturação; teste e documentação.
**Fora (continua exigindo autorização):** mudar fórmulas ou criar indicadores novos; engajamento por mil visualizações; páginas de rede em abas (E4); análise estratégica (E5); relatórios (E7); alterar coleta, dados, Supabase, RGI; tornar a Visão geral a página inicial (decisão D1, abaixo).

## 4. Desenho da página (mobile-first, 1 coluna ≤ 850 px; 2 colunas lado a lado ≥ 1100 px)
```
[Cabeçalho do shell]  [Barra de filtros E2: Ano · Tipo · Trimestre/Mês · Comparar com · Limpar]
[Resumo do período: rótulo, datas, chip completo|parcial|em maturação*, última coleta]
┌─ Facebook ───────────────────────────┐ ┌─ Instagram ──────────────────────────┐
│ ▔ borda superior fina (cor da rede)  │ │ ▔                                    │
│ Seguidores | Publicações |           │ │ Seguidores | Publicações (feed+reels)│
│ Visualizações | Interações           │ │ Visualizações | Interações           │
│ (valor · variação ▲▼ com texto ·     │ │ + linha secundária: Stories          │
│  cobertura n/N quando < 100%)        │ │   publicados / visualizações         │
│ Evolução mensal (1 gráfico, 1 série)│ │ Evolução mensal                      │
│ Destaque: publicação com + views     │ │ Destaque                             │
└──────────────────────────────────────┘ └──────────────────────────────────────┘
[Situação das coletas: "N fontes atualizadas · M com atenção" → link Status das coletas]
[Como ler (1 linha + "Metodologia"): redes não somadas; seguidores ≠ pessoas únicas]
```
- **Menos cartões**: 4 por rede (+ stories do Instagram em linha secundária) em vez dos 12 da página atual.
- **Identificação discreta**: pequeno ícone + nome, borda superior de 3 px na cor da rede (Facebook `#4975bd`, Instagram `#126c4b`), sem fundos coloridos; informação nunca só por cor.
- **Ruído**: avisos técnicos ficam em "Como ler"/Status; só permanecem na página os que mudam a interpretação (parcial, cobertura < 100%, n/d, maturação).
- **Gráficos**: SVG próprio, um por rede, cada um na sua escala, `role="img"` + resumo textual + tabela equivalente colapsável; comparação como linha tracejada cinza.

## 5. Indicadores (somente os já existentes)
| Cartão | Fonte / função reaproveitada | Regra de n/d e cobertura | Variação |
|---|---|---|---|
| Seguidores — Facebook | série diária de `facebook.json`/`account-recovery` (último valor do período) | n/d se não houver valor no período; saldo líquido só com início e fim reais | % e absoluto vs. período-base, se permitido |
| Seguidores — Instagram | `contas.json`/`metricool-account` (valor atual; série só ≥ 17/11/2026) | **n/d explícito** para períodos sem série; sem saldo | bloqueada quando não há base |
| Publicações | `reportMetric(rows,'count')` sobre IDs únicos (feed+reels no IG; stories à parte) | contagem real; período em andamento = "parcial" | idem |
| Visualizações | `metricSum(rows,'views')` com cobertura n/N | mostra "n/N com dado" se < 100%; **nunca** substitui ausente por zero | idem |
| Interações | `metricValue` (definição própria de cada rede, já existente) | idem | idem |
| Stories (IG) | compilado de stories (união por ID Meta × Metricool, precedência já definida) | métrica ausente = n/d; contagem pode ser parcial no trimestre corrente | só em períodos completos |
| Destaque | `ranking(rows,'views')` primeiro item, com link para a publicação | n/d se não houver views | — |
| Evolução mensal | `monthly`/`quarterMonthly` | meses sem dado = lacuna, não zero | linha de comparação opcional |

Impressões do Facebook (zeradas em 100% dos registros): **não exibidas** na Visão geral; seguem apenas onde já existem, com o aviso "origem a confirmar". Alcance: fora da Visão geral.

## 6. Estados do período e selo de maturação
| Estado | Condição | Comportamento |
|---|---|---|
| Completo | período encerrado e base consolidada | variação permitida (E2) |
| Parcial / em andamento | contém hoje (ex.: 2026 T4 em 18/12/2026) | chip "parcial (X de Y dias)" — *dias decorridos não indicam cobertura dos dados*; **comparação bloqueada** com o motivo; sem dado = "sem dados consolidados", nunca zero |
| Em maturação (provisório) | encerrado há < 30 dias | **somente aviso** informativo, não altera valor nem bloqueia comparação; critério **não oficial** até calibração (R3) |
| Sem dados | nenhum registro | cartão n/d com explicação curta |
Decisão D3 abaixo define se o aviso de maturação aparece já na E3 ou fica desligado por configuração (`MATURACAO_DIAS = null`).

## 7. Arquitetura técnica proposta
Recomendação: **vista dentro de `index.html`** (não página nova). Justificativa: reutiliza o carregamento de dados já feito, a barra de filtros do E2, o estado/URL e a navegação; evita duplicar o loader (hoje embutido em `interface/app.js`) e evita risco de regressão na extração.
- **Módulo novo puro** `historico/interface/visao-geral.js` (UMD, testável em Node, sem acesso a DOM): `montarModelo(dados, estado, hoje)` → `{periodo, redes:[{id, cartoes[], serie, destaque, avisos[]}], status}` e `html(modelo)`. Zero fetch, zero efeitos colaterais.
- **CSS novo** `visao-geral.css` (tokens existentes de `shell.css`; sem sobrescrever regras globais).
- **Integração mínima** em `app.js` (≈ 30 linhas): estado `vista='visao-geral'`, chamada a `VISAOGERAL.html(...)`, sem mexer em `render()` das redes.
- **Navegação**: `navegacao.js` → `pronto:true`, `tipo:'link'`, `href:'index.html?vista=visao-geral'`; **continua oculto até a E3 ser aprovada**; links `?rede=` existentes inalterados.
- **URL**: `?vista=visao-geral&ano=…&tipo=…&tri=…&comparar=…` (parâmetros do E2; `rede`/`formato` ignorados e removidos da barra nesta vista).
- **Status**: lê `catalogo.json` via `CATALOGO`/`STATUS` já existentes (contagem de fontes com atenção); falha do catálogo → faixa omitida sem erro.
- **Cache**: novo token `?v=e3-visao-geral` nos arquivos alterados; `test_cache_versions.cjs` atualizado intencionalmente.
- **Zero alteração** em: `historico/app.js`, coletores, workflows, `dados/`, `historico/data/`, `rgi*.js`.

## 8. Plano de entrega (um PR, três commits revisáveis)
| Passo | Entrega | Aceite |
|---|---|---|
| E3.1 Modelo | `visao-geral.js` + testes de unidade com fixtures estáveis | cartões, n/d, cobertura, parcial, bloqueio de comparação, "sem soma entre redes" |
| E3.2 Interface | `visao-geral.css`, integração em `app.js`/`index.html`, gráficos SVG acessíveis | paridade numérica com a página de cada rede (mesmos valores) |
| E3.3 Liberação | `navegacao.js` `pronto:true`, testes de navegador, `E3-VISAO-GERAL.md` | suítes completas verdes, axe 0 violações, 390 px sem rolagem horizontal |
Esforço: 4–5 dias (conforme `PLANEJAMENTO.md`). Reversão: reverter o PR (nenhum dado migrado). Risco: baixo/médio (única alteração em arquivo grande é a integração em `app.js`).

## 9. Estratégia de testes (sem enfraquecer validações; fixtures estáveis)
- **Unidade (Node, fixtures próprias; nunca dependentes da quantidade de alertas reais):** n/d ≠ 0; cobertura n/N; recorte 2025; ano futuro; trimestre em andamento (relógio injetado); comparação bloqueada com motivo; período-base ausente; redes sem soma; alcance ausente da página; destaque vazio; stories n/d.
- **Paridade com dados reais:** para cada rede, valores dos cartões = valores calculados pela página da rede com o mesmo estado (teste que lê os arquivos reais e compara com `reportMetric`/`metricSum`), em 2025, 2026 T1–T3 e T4 parcial.
- **Navegador (Playwright com axe e Montserrat instalados; sem testes ignorados):** render sem erros de console; filtros preservados ao ir e voltar das redes; URL compartilhável; teclado; foco; 1366 e 390 px sem rolagem horizontal; contraste; leitor de gráfico (`role=img` + tabela); espera por condição (`waitForSelector`) em vez de assertivas imediatas.
- **Regressão:** suítes completas atuais (Python, Node, navegador) e CI do GitHub antes de qualquer merge.

## 10. Dependências e relação com outros trabalhos
- **Cron horário (PR #44):** independente. A Visão geral mostra o que existe e a cobertura; não pressupõe frequência de coleta. Se o cron mudar, o painel de status já reflete; a E3 não precisa ser alterada.
- **E6 (status/catálogo):** consumida (somente leitura). **E2:** reutilizada (barra e regras).
- **E4/E5/E7:** a E3 não bloqueia nem é bloqueada por elas; os cartões da E3 serão a base de comparação de paridade da E4.

## 11. Riscos e mitigação
| Risco | Mitigação |
|---|---|
| Leitura enganosa de trimestre recente (maturação) | aviso provisório + bloqueio de comparação parcial; sem alterar números |
| Divergência entre Visão geral e página da rede | teste de paridade numérica obrigatório |
| Seguidores do Instagram sem série | n/d explícito, sem saldo; sem interpolar |
| Stories do trimestre corrente podem estar incompletos (cadência de coleta) | cobertura e "parcial" explícitos; sem prometer completude |
| `app.js` monolítico | integração mínima atrás de módulo puro; sem refatorar `render()` |
| Excesso de cartões/ruído | máximo 4 cartões por rede + linha de stories |
| Cache misturando versões | token `?v=` e teste de versões |

## 12. Decisões que dependem de você (antes de implementar)
| # | Decisão | Recomendação |
|---|---|---|
| D1 | Visão geral vira a **página inicial** (`index.html` sem parâmetros) ou só novo destino do menu? | só destino do menu na E3; trocar a página inicial em etapa posterior, após uso |
| D2 | Cartões por rede | Seguidores, Publicações, Visualizações, Interações (+ stories no Instagram) |
| D3 | Exibir o aviso provisório de "em maturação" (30 dias, não oficial)? | exibir como informação discreta, desligável por configuração |
| D4 | Comparação padrão ao abrir | "período anterior" quando permitido; senão sem comparação com o motivo |
| D5 | Indicador novo "interações por mil visualizações" | **fora** da E3 (continua dependendo de aprovação específica) |
| D6 | Estilo de identificação das redes | ícone + borda superior de 3 px na cor da rede |
| D7 | Texto "Como ler" | 1 linha visível + link para Metodologia |
Pendências externas (não bloqueiam a E3): fuso da planilha; impressões do Facebook zeradas; coleta de série de seguidores do Instagram (confirmar com a Ascom).

## 13. Critérios de aceite da E3
1. Todos os valores batem com os das páginas de cada rede para o mesmo estado.
2. Nenhum zero no lugar de n/d; nenhum total entre redes; nenhuma comparação com período parcial.
3. 2024 ausente; 2025 e anos futuros corretos; T4 2026 como parcial.
4. Suítes completas verdes (Python, Node, navegador sem ignorados) e CI do GitHub verde.
5. axe 0 violações em 1366 e 390 px; teclado e foco completos.
6. Nenhum arquivo de dados, coletor, workflow, Supabase ou RGI alterado.
7. Reversível por revert de um PR.
