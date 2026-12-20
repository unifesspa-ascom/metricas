# Modernização do painel de métricas da Ascom — diagnóstico, proposta e plano

> **Fase 1 — somente planejamento.** Nada do sistema em produção foi alterado: nenhum commit, merge, publicação, dado, fórmula, API ou banco.
> Todo o material está na pasta `proposta-modernizacao/` (fora do código de produção; excluída do Git localmente por `.git/info/exclude`).
> Repositórios analisados: `unifesspa-ascom/metricas` (HEAD `2eb87b1`, pós-PR #38) e `unifesspa-ascom/clipping` (HEAD `04e8c1e`).

**Como ver os protótipos:** abra `proposta-modernizacao/prototipo/index.html` no navegador (arquivo estático, sem servidor). Rotas: Visão geral, Facebook, Instagram, Análise estratégica, Relatórios, Indicador RGI (apenas encaixe), Status das coletas e Metodologia. Os números são **reais**, lidos do repositório em modo somente leitura por `ferramentas/gerar_dados.py` (saída em `prototipo/dados.js`). **Não há dados fictícios nos indicadores**; os únicos textos ilustrativos são rótulos de interface e o texto "análise redigida pela equipe" do relatório.

Imagens de apoio em `comparativo/` (interface atual × proposta).

---

## 1. Diagnóstico da interface atual

### 1.1 Estrutura
- `index.html` é um shell único (≈4,6 KB) que monta tudo por JavaScript (`app.js` ≈ 84 KB em linhas longas, mais `strategy.js`, `accounts.js`, `audience.js`, `features.js`, `exports.js`).
- Menu lateral: abas de rede (Facebook, Instagram), "Análise estratégica" (âncora para uma seção **abaixo** da mesma página), "Relatórios das redes" (abre diálogo), "Indicador RGI" (outra página).
- Cada rede é **uma página única de ≈4.300 px** (medido em 1366×900), com 12 cartões, ~14 seções empilhadas e ≈9.500 caracteres de texto: panorama, evolução mensal, formatos, comparativo, ranking, análise estratégica, evolução da conta, público e horários.
- Filtros: ano, trimestre, mês (somente em alguns contextos). Não há comparação selecionável; o "Comparativo histórico" é um bloco fixo e declara "variação percentual n/d".

### 1.2 Pontos fortes a preservar
Identidade institucional (logomarca, Montserrat, cores), contraste e alvos de toque corrigidos no PR #38 (axe-core: 0 violações), recorte a partir de 2025 com cobertura por indicador ("n/d" ≠ zero), exportação CSV/XLSX, relatório PDF, módulos de estratégia/público/conta já prontos.

### 1.3 Comparação de identidade — Clipping × Métricas (tokens)
| Elemento | Clipping (referência) | Métricas hoje | Ação |
|---|---|---|---|
| Fundo / superfície / texto | `#eef0ef` / `#fff` / `#17251d` | equivalentes (alinhados no PR #38) | manter |
| Acento | `#1d4ed8` (ink `#163fb0`, bg `#eaf0fd`) | azul similar | unificar tokens |
| Fonte | Montserrat 400–800, base 14 px/1,5 | Montserrat | manter |
| Cabeçalho | logomarca 44 px + título 18/800 + subtítulo 12,5 | logomarca + título | manter, adicionar subtítulo institucional |
| Menu lateral | `.app-nav` 250 px, rótulo de grupo, ícones SVG 21 px, item ativo com borda/fundo accent | sidebar parecida, sem ícones em todos os itens, sem grupos | adotar `.app-nav` do Clipping |
| Cartão KPI | raio 14, borda 1 px, sombra `0 14px 36px -26px`, rótulo 11,5/700 caixa alta, valor 28/800 | cartões com ícone decorativo | adotar padrão do Clipping |
| Botões | `.btn` raio 10, `.primary` azul | `.button` similar | unificar |
| Modo escuro | variáveis em `prefers-color-scheme` | parcial | adotar variáveis do Clipping |
| Página de status | aba "Status da coleta" (saúde/eficiência por fonte) | não existe | criar |

O protótipo reutiliza literalmente as variáveis, a classe `.app-nav`, o padrão `.kpi`, `.btn`, `.panel`, `.notice` e `.filters` do Clipping.

---

## 2. Problemas de usabilidade identificados (com evidência)
| # | Problema | Evidência | Gravidade |
|---|---|---|---|
| U1 | Página única muito longa; o que importa se perde | 4.343 px, ~14 seções por rede | Alta |
| U2 | Sem visão consolidada: o gestor precisa abrir cada rede e comparar de memória | não há página inicial | Alta |
| U3 | "Análise estratégica" é âncora no rodapé de cada rede, não destino | link `#strategic-analysis` | Média |
| U4 | Mensagens técnicas e metodológicas misturadas aos resultados | notas sob cartões e blocos "Sobre este recorte" | Alta |
| U5 | Comparação de períodos inexistente na prática | "Variação percentual n/d" fixo | Alta |
| U6 | Cartões "n/d" ocupam espaço sem informar (ex.: Seguidores ganhos/perdidos) | 4 de 5 cartões de conta em n/d no Facebook T3/2026 | Média |
| U7 | Duas redes sem hierarquia comum (cada uma redesenha a página) | estruturas diferentes por rede | Média |
| U8 | Relatório PDF é um subproduto da tela, sem capa/resumo executivo/metodologia dedicada | `reportDocument` | Alta |
| U9 | Filtros inconsistentes entre páginas e diálogos | ano/trimestre no topo; diálogo repete seleção | Média |
| U10 | Sem página de saúde das coletas; 404 de arquivos opcionais no console | 4 arquivos 404 em 2025 T4 / demografia | Média |
| U11 | Ranking com títulos longos domina a tela | linhas de ~4 linhas de texto | Baixa |
| U12 | Não informa "maturidade" do dado (publicações recentes acumulam menos visualizações) | metodologia do manifesto: "resultados individuais não comprovam visualizações ocorridas exclusivamente no trimestre" | Alta (interpretação) |

---

## 3. Arquitetura de navegação

### 3.1 Avaliação da estrutura proposta
| Item proposto | Veredito | Justificativa |
|---|---|---|
| Visão geral | **Manter** | Resolve U2; é a entrada para a gestão |
| Facebook / Instagram | **Manter** | Métricas de cada rede são distintas; páginas separadas evitam somas indevidas |
| Análise de desempenho | **Manter**, renomear **"Análise estratégica"** | Já é o nome usado e esperado; agrupa abas (Formatos, Dias e horários, Conteúdos, Entre redes, Perguntas e limites) |
| Conteúdos em destaque | **Fundir** em Análise (aba "Conteúdos") e em cada rede (aba "Publicações") | É o mesmo ranking e os mesmos filtros; página própria duplicaria dados (redundância) |
| Perfil do público | **Fundir** em cada rede (aba "Audiência") | Dados atuais são **retrato único** (Metricool, 17/12/2026), sem série nem comparação; não sustenta uma página própria. Reavaliar se houver série mensal |
| Relatórios | **Manter** | Destino próprio para mensal/trimestral/anual |
| Indicador RGI | **Manter sem alterar metodologia** | Apenas reposicionado e com visual alinhado |
| Status das coletas | **Manter** | Espelha o Clipping; tira ruído técnico das páginas de resultado |

### 3.2 Estrutura recomendada (7 destinos, 5 grupos)
```
NAVEGAÇÃO            Visão geral
REDES SOCIAIS        Facebook · Instagram
INTELIGÊNCIA ESTRATÉGICA   Análise estratégica
PRESTAÇÃO DE CONTAS  Relatórios · Indicador RGI
SISTEMA              Status das coletas   (• indicador de alertas)
```
Redundâncias eliminadas: "Conteúdos em destaque" (rede/Análise) e "Perfil do público" (rede). Resultado: **7 destinos** (aprovados preliminarmente) em vez de 9, sem perda de funcionalidade (nada é removido — apenas reagrupado).

### 3.3 Justificativa de cada página
- **Visão geral:** responde "como estamos?" em 1 tela: seguidores, crescimento, publicações, visualizações, interações, stories, evolução mensal, destaques e situação das coletas — **uma coluna de KPIs por rede**, nunca somadas.
- **Facebook / Instagram:** abas Resumo · Formatos · Publicações · (Stories) · Audiência — reduz 4.300 px para blocos sob demanda.
- **Análise estratégica:** responde perguntas com amostra e limites; não recomenda sem sustentação.
- **Relatórios:** produto para a Reitoria.
- **Indicador RGI:** prestação de contas (inalterado).
- **Status das coletas:** confiança nos dados e transparência.

---

## 4. Visão geral executiva (protótipo `#/visao-geral`)
Conteúdo por rede (bloco Facebook e bloco Instagram lado a lado em fluxo vertical, mesma ordem):
1. Seguidores atuais e **crescimento da audiência** (saldo líquido no período; n/d quando não há série).
2. Publicações, visualizações, interações, visualizações por publicação, interações por mil visualizações (**proposta nova**, marcada).
3. Instagram: stories publicados e visualizações de stories.
4. Evolução mensal (um gráfico **por rede**, cada um na sua escala; linha tracejada = período de comparação).
5. Destaques (publicação com mais visualizações do período).
6. Situação das coletas (chips) com link para o Status.
7. Faixa "Como ler": redes não são somadas; seguidores não são pessoas únicas.

**Alcance:** no Instagram é individual por publicação e não pode ser somado; propõe-se exibir "alcance médio por publicação" (rotulado) somente na página Instagram. No Facebook o alcance por publicação **não existe** na base consolidada.

---

## 5. Páginas por rede
**Facebook:** Resumo (KPIs + visualizações/interações por mês + formatos), Formatos (barras + tabela com n), Publicações (ranking ordenável), Audiência (série diária de seguidores desde 01/01/2025 + retrato do público).
**Instagram:** idem + **Stories** (publicados, visualizações, por story) e Audiência (série diária anterior a 17/11/2026 indisponível → "n/d" explícito).
**Redução de ruído:** textos técnicos saem para Status/Metodologia; ficam nas páginas só os alertas que mudam a interpretação (cobertura, período parcial, n pequeno).

## 6. Análise estratégica — o que os dados respondem (protótipo `#/analise`)
| Pergunta | Responde? | Amostra (2025+) | Limite principal |
|---|---|---|---|
| Quais formatos têm melhor desempenho? | Sim, descritivo | FB 716 · IG 1.457 posts | não controla pauta/impulsionamento |
| Quais conteúdos geram mais interações? | Sim (ranking) | idem | não explica o porquê |
| Dias/horários de melhor resultado? | Parcial | 3 bases com `published_at` (hora) | **fuso não especificado na planilha**; células com n<10 esmaecidas |
| Evolução da audiência? | FB sim; IG não | FB 715 dias; IG ≥ 17/11/2026 | IG sem série longa |
| Indicadores subindo/caindo? | Sim, em períodos completos | 7 trimestres | 2025 sem ano anterior; parciais não são comparados |
| Estratégias a investigar? | Hipóteses | — | exige teste planejado |
| Diferenças entre redes? | Parcial | — | métricas e públicos distintos |

Regras: correlação ≠ causalidade (aviso fixo); toda barra/célula mostra **n**; amostras pequenas (<30 em barras, <10 em células) são sinalizadas; **nenhuma recomendação automática**.

## 7. Visualização de dados
Linhas para evolução; barras para comparações; **barras horizontais para rankings e formatos**; mapa de calor só para dia × faixa; cartões com variação (▲▼ com texto, não só cor); chip de cobertura ("completo/parcial/sem dados"); tabelas ordenáveis com `aria-sort`; tooltips em `<title>` SVG e `title`. Sem gráficos decorativos nem pizza para n pequeno. Uma cor por rede (Facebook `#4975bd`, Instagram `#126c4b`), cinza tracejado para comparação. Todos os gráficos têm `role="img"` e resumo textual.

## 8. Filtros (barra única, igual em todas as páginas)
Ano · Trimestre · Mês · (Rede) · (Formato) · Comparar com {período anterior | mesmo período do ano anterior | sem comparação}, mais um resumo do período com chip **completo/parcial**.
Regras implementadas no protótipo (e a replicar):
- anos = anos dos dados + ano corrente; **exercícios futuros entram sozinhos**; **2024 inexistente** (recorte institucional);
- 2025 × "mesmo período do ano anterior" → "indisponível: ano anterior fora do recorte";
- trimestre em andamento (2026 T4) → "sem dados consolidados", nunca zero;
- ano parcial compara apenas **trimestres comuns** (ex.: 2026 T1–T3 × 2025 T1–T3);
- comparação bloqueada se a base não estiver consolidada.

## 9. Relatórios institucionais (protótipo `#/relatorios`)
Modelo de 5 páginas A4: Capa · Resumo executivo (texto gerado só com números do período + KPIs) · Gráficos (um por rede) · Destaques + análise da equipe (campo livre) · Metodologia, fontes e cobertura; rodapé institucional e paginação. Tipos: **mensal, trimestral, anual** (anual completo só com 4 trimestres; senão "parcial"). Saída PDF e CSV. Reaproveita `reportDocument`/`reportBundle` e `exports.js`.
**Cuidado de conteúdo:** o protótipo evidenciou que as visualizações do Facebook em 2026 T3 (24.253) caíram 65,8 % sobre T2 (70.892), com 45 × 84 publicações — antes de qualquer relatório à Reitoria é preciso verificar maturidade do dado (publicações recentes acumulam menos visualizações) e adotar a regra de rotular períodos recentes como "em maturação".

## 10. Status das coletas (protótipo `#/status`) e erros 404
Seções: fontes e última atualização (lidas dos próprios arquivos) · integração dos stories (últimas execuções: completa/parcial/falha, versão da API, cabeçalho inicial v21.0) · cobertura histórica por trimestre · alertas de inconsistência (com "onde aparece nas páginas") · arquivos opcionais ausentes.
**Achado real:** `dados/metricas.json` está desatualizado desde 11/11/2026 (alimenta só o `painel-anterior.html`); **é mantido sem desativação** (arquivo e fluxos `update-metrics.yml`/`backfill.yml`/`painel-anterior.html` permanecem); no máximo rotulado como "legado" na página de status, se aprovado.
**Alertas que permanecem visíveis nas páginas de resultado:** período parcial, cobertura (n/N), n pequeno, "n/d ≠ zero", fuso da planilha, alcance não somável, recorte 2025+.
**Proposta para os 404:** gerar na CI um `historico/data/catalogo.json` (lista de arquivos existentes por fonte e período). O front consulta o catálogo e só faz `fetch` do que existe; ausência **esperada** vira "sem dados" (sem 404); ausência **inesperada** (catálogo diz que existe e falha) vira alerta no Status. Alternativa mínima (1 dia): tratar o 404 de estratégia/colaborações/demografia fora do conjunto de meses conhecidos sem requisição (regra por data inicial das fontes).

---

## 11. Matriz de disponibilidade e confiabilidade dos indicadores
Legenda: ✔ disponível · ◐ parcial · ✖ indisponível. "Nova integração" = precisa de coleta não existente.

| Indicador | Definição | Fonte | Fórmula | Disponib. histórica | Atualização | Limitações | Comparável? | Nova integração |
|---|---|---|---|---|---|---|---|---|
| Seguidores FB | Seguidores da página (retrato diário) | Supermetrics (`page_followers`) + Meta direta | último valor do dia | ✔ 17/12/2024–16/12/2026 (715 dias ≥2025) | diária | retrato, não soma | ✔ entre datas | não |
| Seguidores IG | Seguidores do perfil | Meta direta (`contas.json`) | último valor | ◐ só a partir de 17/11/2026 (+ valor atual) | diária | sem série longa | ◐ | **sim** (histórico) ou aguardar |
| Crescimento da audiência | Saldo líquido de seguidores | derivado | valor_fim − valor_início no período | FB ✔ · IG ✖ | diária | ganhos/perdas separados só em Metricool | FB ✔ | IG: sim |
| Publicações | Contagem de posts/reels no feed | Planilha consolidada → Metricool/Meta (T4) | contagem de IDs únicos | ✔ 2025 T1–2026 T3; T4 parcial | trimestral/consolidada | feed ≠ stories | ✔ períodos completos | não |
| Stories publicados | Contagem de stories | Planilha; Graph API (observação) | contagem | IG ✔ 2025+; FB stories só 2026 T4 | planilha estática; stories a cada 3 h | observação pode perder stories entre coletas | ◐ | não |
| Visualizações | Soma de visualizações por publicação | Planilha/Metricool | Σ views (com cobertura n/N) | ✔ | idem | **acumulado por publicação, não "no trimestre"**; maturidade | ◐ (recentes subestimados) | não |
| Alcance (IG) | Alcance individual por publicação | Planilha | exibir **média por publicação**; nunca somar | IG ✔ posts/stories; FB ✖ | idem | não é pessoas únicas | ✖ soma | FB: sim |
| Interações | FB: reações+comentários+compartilhamentos · IG feed: curtidas+comentários+compartilhamentos+salvamentos · Stories: curtidas+respostas | Planilha | fórmula atual (`metricValue`) | ✔ | idem | definição difere por rede | ✔ dentro da rede | não |
| Engajamento (proposto) | Interações por mil visualizações | derivado | interações / visualizações × 1000 | ✔ onde ambas existem | idem | **fórmula nova, requer aprovação**; redes diferem | ◐ | não |
| Visualizações por publicação | média | derivado | views / n | ✔ | idem | sensível a n e maturidade | ✔ | não |
| Desempenho por formato | média de views por formato com n | Planilha | agrupamento por `format` | ✔ | idem | formatos FB (imagem/vídeo/reel) ≠ IG (imagem/carrossel/reel) | dentro da rede | não |
| Dias e horários | mediana de views por dia × faixa | Planilha (`published_at`) | mediana por célula, n exibido | ✔ 2025+ | estática | **fuso não especificado**; pauta confunde | descritivo | não |
| Perfil do público | cidades, países, horários ativos | Metricool (retrato 17/12/2026) | percentuais da fonte | ✖ série; ✔ retrato | sob demanda | sem série → sem comparação | ✖ | **sim** (coleta mensal para série) |
| Cobertura de coleta | n com valor / n registros | todas | known/total | ✔ | — | — | — | não |
| Impressões FB | impressões da publicação | Planilha | — | **✖** (zero em 716/716 registros) | — | zerada em 100% dos registros; origem a confirmar com a Ascom; sem inferência | ✖ | confirmar com a Ascom |
| Indicador RGI | metodologia vigente | Supabase (resumos) | **inalterada** | ✔ | sync | — | — | não (fora do escopo) |

Regras transversais: ausência ≠ zero; nenhum indicador marcado ✖ é apresentado como disponível; "proposta" aparece rotulada no protótipo.

---

## 12. Interface atual × proposta
| Dimensão | Atual | Proposta |
|---|---|---|
| Entrada | direto em uma rede | **Visão geral** executiva |
| Altura da página de rede | ≈4.300 px, 14 seções | abas; ≈1.000 px por aba |
| Comparação | n/d fixo | filtro com 3 modos e regras de integridade |
| Análise estratégica | âncora no rodapé | página própria com amostra e limites |
| Mensagens técnicas | misturadas ao conteúdo | Status das coletas; só alertas relevantes ficam visíveis |
| Relatórios | diálogo + PDF da tela | página de relatórios com modelo de 5 páginas |
| Identidade | parecida | tokens/`.app-nav`/`.kpi` do Clipping |
Imagens: `comparativo/atual-*.png` × `comparativo/proposta-*.png`.

## 13. Reaproveitamento × desenvolvimento
**Reaproveitar (sem reescrever a lógica):** `validateBundle`, `applyTemporalCut` (recorte), `metricSum`/`metricValue`, coleta de dados, `features.js` (config/range/prepareRows), `exports.js` (CSV/XLSX), `reportDocument`/`reportBundle` (PDF), `strategy.js`, `accounts.js`, `audience.js`, `rgi.js`/`rgi-config.js`, `usability.css` (acessibilidade do PR #38), testes existentes.
**Desenvolver:** shell com `.app-nav` agrupado e roteamento; barra de filtros única; Visão geral; abas das redes; módulo de gráficos SVG acessíveis; página Análise; modelo de relatório (capa/resumo/metodologia); Status das coletas + catálogo de arquivos; regras de comparação (períodos comuns/completos); selo de "maturidade"; testes de navegador por página.

## 14. Melhorias prioritárias
1. Visão geral executiva + shell de navegação (impacto máximo, risco baixo).
2. Barra de filtros e regras de comparação seguras.
3. Reorganização das páginas de rede em abas.
4. Status das coletas + eliminação dos 404 (catálogo).
5. Novo modelo de relatório PDF.
6. Análise estratégica com amostras e limites.
7. Selo de maturidade dos dados (decisão metodológica).

## 15. Riscos técnicos
| Risco | Mitigação |
|---|---|
| `app.js` monolítico (84 KB em linhas longas) dificulta mudança segura | extrair módulos gradualmente atrás dos testes atuais; sem reescrita total |
| Regressão nos 14 testes de navegador / 201 de unidade e no recorte 2025+ | manter a suíte do PR #38 como porta de entrada de cada etapa; novos testes por página |
| Cache de JS/CSS misturando versões | manter o token `?v=` por release (feito no PR #38) |
| Somas/comparações indevidas na Visão geral | regras do protótipo viram testes (sem soma entre redes; períodos parciais não comparam) |
| Dados recentes subestimados (maturidade) induzirem leitura errada | selo "em maturação" + decisão institucional |
| Fórmula nova (engajamento) | só entra com aprovação; hoje marcada "Proposta" |
| Fuso da planilha desconhecido | confirmar com a Ascom antes de promover recomendações de horário |
| Dependência de Supabase/Metricool/Meta | Status das coletas; falha degrada para "sem dados", nunca para zero |
| Acessibilidade em gráficos | `role=img`, resumo textual, tabela equivalente, contraste validado com axe |
| Escopo: RGI | nenhum código de cálculo do RGI será tocado |

## 16. Plano de implementação por etapas
| Etapa | Entrega | Complexidade | Esforço estimado* | Dependências |
|---|---|---|---|---|
| E0 | Aprovação dos protótipos e das decisões (seção 18) | — | — | usuário |
| E1 | Shell: tokens do Clipping, `.app-nav` agrupado, roteamento por hash, rodapé; páginas atuais encaixadas sem mudar conteúdo | Média | 3–4 dias | E0 |
| E2 | Barra de filtros única + regras de comparação (períodos comuns/completos, recorte) + testes | Média/Alta | 4–5 dias | E1 |
| E3 | Visão geral executiva | Média | 4–5 dias | E2 |
| E4 | Páginas Facebook/Instagram em abas (reuso dos blocos atuais) + módulo de gráficos | Alta | 6–8 dias | E2 |
| E5 | Análise estratégica (formatos, horários, conteúdos, entre redes, limites) | Média | 4–5 dias | E4 |
| E6 | Status das coletas + `catalogo.json` na CI + fim dos 404 | Média | 4 dias | E1 |
| E7 | Relatórios (modelo mensal/trimestral/anual) | Alta | 6–8 dias | E3–E5 |
| E8 | Acessibilidade, responsividade, desempenho, documentação, treinamento | Média | 3 dias | todas |
*Estimativa de uma pessoa com o código atual, sem retrabalho de requisitos; PRs separados por etapa, com testes antes/depois e sem tocar dados históricos, RGI ou fórmulas.

## 17. Preservação do PR #38
Invariantes do plano: recorte 2025+ (e anos futuros), arquivos de 2024 intactos, "n/d ≠ zero", alcance não somável, segurança e leitura anônima do `rgi.html`, cabeçalho `api_version_initial`, contraste e alvos de toque, versionamento de cache, suíte completa como porta de qualidade (Node 203 · Python 206 · navegador 14).

## 18. Decisões pendentes (suas)
1. ~~Estrutura de navegação~~ — aprovada preliminarmente (7 destinos; Conteúdos em destaque e Perfil do público como abas). Aguarda avaliação visual.
2. Aprovar o indicador **"Interações por mil visualizações"** (fórmula nova) ou manter só os existentes?
3. **Maturidade** — aprovada a indicação "em maturação"; falta aprovar os critérios objetivos (seção 20.1).
4. Confirmar com a Ascom: fuso da planilha; impressões do Facebook zeradas; se haverá coleta de série de seguidores do Instagram e coleta mensal de demografia.
5. ~~Catálogo~~ — aprovado (seção 20.2); implementação só após aprovação visual.
6. Destinatário e formato do relatório à Reitoria (tom, tamanho, campo de análise livre).
7. ~~Aposentar `painel-anterior.html` e `dados/metricas.json`~~ — **decidido: mantidos sem desativar** (arquivos e rotinas legados intactos).

## 19. Limitações desta análise
Protótipos usam os dados consolidados até 2026 T3 (T4 em andamento aparece como "sem dados consolidados"); não foram testados com leitor de tela nem em navegadores além do Chromium; gráficos do protótipo são SVG simples (a implementação final deve revisar escalas e tooltips); não foi consultado o Supabase; a Visão geral do protótipo usa os arquivos locais, não as tabelas de resumo de stories.


---

## 20. Decisões técnicas aprovadas (revisão após a avaliação preliminar)

**Escopo desta fase:** nenhuma implementação definitiva; repositório de produção, dados, fórmulas, APIs, banco e rotinas legadas **não foram alterados**. O protótipo vive só nesta pasta, com tema **claro** e identidade do Clipping (o modo escuro automático foi removido do protótipo; poderá ser etapa opcional futura).

### 20.1 Selo "em maturação" — critérios objetivos (proposta para aprovação)
Motivo: visualizações de publicações do feed são acumuladas por publicação; períodos recém-encerrados ficam subestimados (ex.: Facebook 2026 T3: 24.253 visualizações e 45 publicações contra 70.892 e 84 em T2).
- **Regra provisória R1 (NÃO oficializada — decisão de 18/12/2026):** período encerrado há **menos de N = 30 dias** → selo "em maturação" (no protótipo: constante `MATUR_DIAS`).
- **Regra R2 (obrigatória):** período em andamento → selo "parcial" (já em uso) e comparações bloqueadas.
- **Regra R3 (calibração, depende de nova coleta):** repetir a leitura das mesmas publicações em D+7/14/30/60/90 e medir quanto o acumulado ainda cresce; N passa a ser o prazo em que o crescimento mediano cai abaixo de um limiar (ex.: 2%) a definir com a Ascom. Hoje `posts.json` guarda só o último valor, então a calibração exige novos retratos (o ledger de stories já tem múltiplos retratos).
- O selo **não altera nenhum número**; só avisa. Comparar período maduro com período em maturação continua permitido, mas com aviso.

### 20.2 Catálogo automático (aprovado; especificação)
- **Arquivo:** `historico/data/catalogo.json` — `{gerado_em, fontes:{workbook:[períodos], metricool_snapshots:[...], account_recovery:[...], demografia:[...], estrategia:[...], colabs:[...]}, arquivos:{caminho:{bytes, atualizado}}}`.
- **Geração:** workflow dedicado e pequeno (ex.: `catalogo.yml`), disparado por push em `historico/data/**` e `dados/**`, com `concurrency` próprio; **não edita** os fluxos de coleta existentes.
- **Front:** só faz `fetch` de arquivos listados. Ausência esperada → "sem dados" (sem 404). Ausência inesperada (listado e falhou) → alerta na página de Status.
- **Testes:** catálogo vs. diretório real; front não pede arquivo fora do catálogo; falha do catálogo → fallback para a regra atual (nenhuma regressão).
- **Alternativa mínima:** regra por datas de início de cada fonte.
- **Reversão:** remover o catálogo faz o painel voltar ao comportamento atual.

### 20.3 Impressões do Facebook zeradas
Valor zero em **716/716** registros desde 2025. **Não** será classificado como ausência de coleta sem confirmação da Ascom: o painel mostra o valor como informado, com aviso "origem a confirmar", e nada é inferido ou escondido automaticamente.

### 20.4 Demais diretrizes
- Arquivos e rotinas legados (`dados/metricas.json`, `painel-anterior.html`, `update-metrics.yml`, `backfill.yml`): **mantidos**.
- Fórmulas novas (ex.: "Interações por mil visualizações"): **apenas propostas**, rotuladas "Proposta" no protótipo; nenhuma entra em produção sem aprovação específica.
- Metodologia do RGI: **preservada** (apenas reposicionamento visual).
- Tema claro e identidade do Clipping têm prioridade.

---

## 21. Etapas E0–E8 detalhadas
Cada etapa = um PR separado, com suítes (Node, Python, navegador) antes/depois, sem tocar dados históricos, RGI ou fórmulas. Reversão = reverter o PR (nenhuma etapa migra dados).

| Etapa | O que muda | Arquivos principais | Testes / aceite | Reversão e risco |
|---|---|---|---|---|
| **E0** Aprovação | Nada no código. Avaliação visual do protótipo, decisões da seção 18, critérios de maturação | — | Aprovação escrita | — · risco: nenhum |
| **E1** Shell | Tokens do Clipping (tema claro), cabeçalho, menu lateral `.app-nav` com 7 destinos e grupos, roteamento por hash (links antigos continuam válidos), rodapé. Conteúdo atual encaixado sem mudar | `index.html`, `historico/interface/*.css`, roteador novo; `historico/app.js` **intacto** | Testes atuais passam sem alteração; novo teste de rotas; contraste AA e foco; versão de cache | PR revertível · risco baixo/médio (CSS global) |
| **E2** Filtros | Barra única (Ano, Trimestre, Mês, Rede, Formato, Comparar com); regras: recorte 2025+, anos futuros automáticos, período comum, base consolidada | `historico/interface/features.js` e novo módulo de filtros | Testes do recorte e de comparações; URL params antigos | Revertível · risco médio (regras de comparação) |
| **E3** Visão geral | Página nova de KPIs por rede, evolução, destaques, status resumido, **modo trimestre em andamento (parcial)** e selo de maturação | módulo novo; leitura dos dados existentes | n/d≠zero, cobertura n/N, bloqueio de comparação parcial; mobile 390 px | Revertível · risco baixo |
| **E4** Redes | Facebook/Instagram em abas (Resumo, Formatos, Publicações em destaque, Stories, Audiência); módulo de gráficos (uma série por gráfico, sem somar redes) | blocos atuais reaproveitados | Paridade numérica com a página atual (mesmos valores); acessibilidade de tabelas | Revertível · risco médio/alto (volume) |
| **E5** Análise estratégica | Abas Formatos, Dias e horários, Conteúdos, Entre redes, Perguntas e limites; amostra e "correlação ≠ causa" visíveis | módulo novo | n mínimo, fuso declarado, textos de limite | Revertível · risco baixo |
| **E6** Status e catálogo | Página de Status; `catalogo.json` por workflow dedicado; fim dos 404 esperados | `status` novo; `.github/workflows/catalogo.yml` (novo); **coletores existentes intactos** | Catálogo vs. disco; fallback; zero 404 esperados na produção | Remover workflow/arquivo · risco médio (CI) |
| **E7** Relatórios | Modelo mensal/trimestral/anual (A4), impressão/PDF institucional | módulo novo | Impressão em A4; números iguais às páginas; CSV mantido | Revertível · risco médio/alto |
| **E8** Fechamento | Acessibilidade, responsividade, desempenho, documentação, treinamento | docs, ajustes | Auditoria WCAG AA, suítes completas, verificação em produção (checklist do PR #38) | — · risco baixo |

**Fora de qualquer etapa sem nova autorização:** partição de `stories.json`, mudanças no RGI, novas coletas/backfill, desativação de legados, novas fórmulas em produção.


---

## 22. Diretrizes aprovadas após a revisão independente (registro; nada disto foi implementado além da E1)

**Autorização vigente:** E1 concluída e publicada; **E2 em revisão** (`docs/modernizacao/E2-FILTROS.md`). A próxima etapa só começa com nova autorização.

### 22.1 Nova ordem das etapas
E0 (concluída) → **E1 Shell** → **E2 Filtros** → **E6 Status das coletas + catálogo** (antecipada) → E3 Visão geral → E4 Redes em abas → E5 Análise estratégica → E7 Relatórios → E8 Fechamento.

### 22.2 Diretrizes de interface para as próximas etapas
- **Visão geral:** reduzir a quantidade de cartões; priorizar indicadores executivos.
- **Identificação por rede:** discreta (ex.: pequeno marcador/ícone), sem cores fortes dominando a tela; avaliar **bordas superiores coloridas** nos cartões, como no Clipping.
- **Menos ruído:** reduzir avisos e textos técnicos nas páginas de resultado; concentrar explicações metodológicas em áreas auxiliares (Metodologia/Status).
- **Maturação:** o critério de 30 dias **não é oficial**; segue como proposta provisória até calibração e aprovação.
- **Fórmulas:** nenhuma fórmula nova será implementada sem autorização específica.

### 22.3 Escopo e entrega da E1 (implementada)
Shell com identidade do Clipping, cabeçalho e conteúdo em largura total, menu lateral rente à borda, menu recolhível no celular (botão hambúrguer, teclado), registro de navegação com os sete destinos aprovados (Visão geral e Status das coletas ficam **ocultos** até as etapas E3/E6 — sem páginas vazias), sem alterar dados, fórmulas, RGI, Supabase, coletores ou rotinas. Detalhes em `docs/modernizacao/E1-SHELL.md`.

---

## Atualização do programa — 20/12/2026 (revisada após a integração de #46, #59 e #60)

Detalhes das investigações em `AUDITORIA-2026-12-20.md` (mesma pasta).

### Concluído e publicado (`main` em `3f2abd2`)
E1 shell/navegação · E2 filtros e períodos · E3 Visão geral como página inicial (#46) · Análise estratégica e Relatórios como páginas independentes, com configuração, seleção de conteúdo, pré-visualização A4, PDF, Excel e impressão explícita (#59) · E4 Facebook e Instagram em cinco abas, componentes compartilhados, exportação com escopo explícito e fontes independentes (#60) · E6 Status das coletas e RGI. Validação em produção (desktop e celular, dados reais): axe 0 violações, CSV/XLSX/PDF, sem impressão automática.

### Estado mantido por decisão do programa
Integração institucional desativada · backup desligado (PR #55 aberto) · coleta de stories a cada 3 h · PR #44 sem merge · sem importação histórica · Supabase sem alterações.

### E5 e E7 — o que efetivamente falta (sem recriar o que o #59 entregou)
O #59 já cobre: análise com abas Desempenho, Destaques, Formatos, Dias e horários, Audiência e Comparativos; filtros de período; relatório com modelos Executivo/Gerencial/Completo/Personalizado, períodos mensal/trimestral/anual, seleção de seções, pré-visualização A4, Baixar PDF, Excel, Imprimir e "Considerações institucionais".

| Etapa | Lacuna real | Evidência |
|---|---|---|
| E5 | Texto de **limites da análise** ("amostra", n mínimo, "correlação não é causa", fuso declarado) ainda não existe nas abas | nenhuma ocorrência de "correlação"/"amostra" em `areas.js`, `strategy.js` ou `app.js` |
| E5 | Seção "Perguntas e limites" (o que a análise não responde) | não existe |
| E7 | **Paridade relatório × páginas** automatizada (números do relatório iguais aos das abas) | só há testes de estrutura |
| E7 | Seção Stories do relatório mostra só a contagem ("provisória"); avaliar incluir alcance/visualizações/respostas já existentes nas abas | relatório Instagram T3/2026 mostra apenas "425" |
| E7 | Filtro de formato no PDF (pendência registrada na E2) | `E2-FILTROS.md` §6 |
| E7 | Revisão do texto institucional padrão com a Ascom | conteúdo, não código |

### Pendências em três categorias

**A. Obrigatórias para o encerramento do programa**
1. Status das coletas: restabelecer (pela equipe, na automação externa) as sincronizações do Supabase e a etapa de stories do Facebook; confirmar recuperação no painel.
2. Mensagem clara para "Última coleta" em períodos históricos (ver §Datas na auditoria) — correção de interface, em PR próprio.
3. Backup: chave `age` offline, limite de cobrança US$ 0, login de backup, segredos, execução manual, teste de recuperação; só então mesclar o #55 e habilitar agendamentos.
4. Integração institucional, **nesta ordem**: (i) backup validado → (ii) importação histórica autorizada → (iii) conciliação → (iv) homologação → (v) validação em paralelo com o painel atual → (vi) só então ativação pública da nova base.
5. E5/E7: itens "limites da análise" e "paridade relatório × páginas" acima.
6. E8: revisão final de documentação, treinamento da equipe e limpeza das branches integradas.
7. Decisão sobre o PR #44 (recomendação na auditoria: não mesclar agora).

**B. Melhorias recomendadas**
- Stories de Instagram: linhas com origem "Metricool" mostram visualizações/alcance n/d e respostas 0 (investigar se o 0 é informado pela fonte).
- Seção de Stories no relatório com métricas, não só contagem.
- Filtro de formato no PDF.
- Aviso de defasagem na própria aba Stories quando o resumo do Supabase estiver atrasado.
- Alerta externo para falha da automação diária (hoje não há acesso aos registros de execução).

**C. Evoluções futuras**
- Coleta de stories mais frequente, caso a decisão sobre o #44 seja favorável e o agendador do GitHub se mostre confiável.
- Relatórios agendados/automáticos; modelos institucionais adicionais.
- Painel de qualidade dos dados por fonte; comparação entre períodos personalizados.

### Cronograma objetivo e critérios de aceite
*Proposta, sujeita à revisão após a auditoria de aproveitamento das métricas.*

Datas a partir da autorização de cada item; itens dependentes do usuário marcados (U).

| # | Entrega | Prazo | Critério de aceite |
|---|---|---|---|
| 1 | Restabelecer sincronizações Supabase e stories FB (U) | até 23/12 | catálogo mostra as 4 fontes "Atualizada"; `sincronizado_em` do dia |
| 2 | PR "Última coleta" com data de coleta/importação/arquivo distintas | 23/12 | nenhum "n/d" nu em período histórico; mensagem explícita; testes e axe verdes |
| 3 | Decisão #44 | 26/12 | decisão registrada; se mesclar, base atualizada e 7 dias de monitoramento |
| 4 | E5 — limites da análise | 29/12 | texto visível em cada aba; teste de presença; axe 0 |
| 5 | E7 — paridade e Stories no relatório | 02/01 | teste automatizado relatório = páginas em 3 períodos × 2 redes |
| 6 | Backup validado (U) | 05/01 | execução manual + recuperação com manifesto SHA-256 conferido |
| 7 | Importação histórica autorizada + conciliação | após 6 | relatório de conciliação sem divergências não explicadas; autorização expressa |
| 8 | Homologação + validação em paralelo (≥ 7 dias) | após 7 | valores do painel atual = nova base nos indicadores públicos |
| 9 | Ativação pública da nova base | após 8 | autorização expressa; reversão testada |
| 10 | E8 — encerramento | após 9 | suítes completas, auditoria WCAG, documentação e branches limpas |
