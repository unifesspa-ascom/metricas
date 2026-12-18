# E1 — Shell do painel (identidade do Clipping)

Autorizada exclusivamente a E1 do plano de modernização (`PLANEJAMENTO.md`). Sem alterações em dados históricos, fórmulas, metodologia do RGI, Supabase, coletores, rotinas automáticas ou estrutura dos arquivos de dados.

## O que mudou
| Arquivo | Mudança |
|---|---|
| `historico/interface/shell.css` (novo) | Tokens, tipografia Montserrat, cabeçalho, menu lateral, botões e estados de seleção copiados do Clipping; cabeçalho e conteúdo sem largura máxima; menu recolhível ≤ 850 px |
| `historico/interface/navegacao.js` (novo) | Registro dos 7 destinos em 5 grupos, montagem do menu e comportamento do botão hambúrguer (aria-expanded, Esc, foco) |
| `historico/interface/painel.css` | Mantém só os componentes de conteúdo (cartões/painéis/títulos); regras de shell migraram para `shell.css` |
| `index.html`, `rgi.html` | Botão de menu, `aside.app-nav` gerado pelo registro, scripts/CSS com `?v=e1-shell` |
| `historico/interface/app.js` | Abas de rede ganham ícone e classe `nav-item` (id, `role=tab`, `data-p` e teclado inalterados) |
| `historico/interface/rgi.css`, `strategy.css` | Remoção de regras do menu antigo (`.side-link`) |
| `tests/test_shell_e1.cjs`, `tests/browser/shell.browser.cjs` (novos); `tests/test_cache_versions.cjs` | Registro, estrutura, tokens do Clipping, cache, responsividade em 8 larguras, teclado, axe WCAG 2.2 AA, Montserrat × alternativa |

## Destinos
Registro em `navegacao.js`. Em produção aparecem apenas os destinos prontos: Facebook, Instagram, Análise estratégica, Relatórios, Indicador RGI. **Visão geral (E3)** e **Status das coletas (E6)** já constam no registro com `pronto:false` e **não são exibidos**. Para liberar um destino: implementar a página e trocar `pronto` para `true`.

## Links e funcionalidades preservados
`index.html`, `index.html?rede=instagram`, `rgi.html`, âncora `#strategic-analysis`, botão `#btnReportNav` (abre o diálogo de relatório), IDs `#tabs`, `#tab-facebook`, `#tab-instagram`, navegação por setas entre as abas.

## Reversão
Reverter o PR restaura o menu anterior; nenhum dado é migrado.
