# E4 — Páginas do Facebook e do Instagram em abas

Base: `codex/areas-painel` (PR #59, `7e3c80f`), que está sobre o #46 (`fc9dfa3`). Branch exclusiva: `claude/e4-redes-abas`. A branch do Codex não foi alterada. Sem mudança em dados, coletores, workflows, banco ou metodologia.

## O que muda
Cada rede passa a ter cinco abas, no mesmo padrão visual das abas da Análise estratégica (botão branco, borda `#d4dcd6`, ativa em azul):

| Aba | Conteúdo (blocos já existentes) |
|---|---|
| Resumo | Panorama (cartões), evolução mensal/diária, comparação de períodos (E2), comparativo histórico, **Evolução da conta** |
| Formatos | Formatos publicados (gráfico) e tabela **Desempenho por formato** (publicações, visualizações e interações por formato; sem linha de total; parcial sempre com cobertura; n/d ≠ zero) |
| Publicações em destaque | Ranking de postagens (classificação, formato, busca, "ver mais") |
| Stories | Tabela de stories do período (Instagram e Facebook) ou aviso de ausência |
| Audiência | Perfil do público (retrato datado, independente do período) |

A metodologia ("Alcance, visualizações e impressões são métricas distintas…") aparece em todas as abas. Evolução da conta só no Resumo e Perfil do público só na Audiência (por CSS, `body[data-aba]`; continuam montados por `accounts.js` e `audience.js`).

## Preservado
Filtros da E2 (ano, tipo, trimestre, mês, formato, comparação) e sessão de filtros; Visão geral (sem abas de rede); relatório/PDF rápido; exportações; deep links antigos. Novos: `?aba=` (o Resumo não polui a URL) e `#audience`. A aba é mantida ao trocar de rede. Teclado: setas, Home e End (roving tabindex), `role=tablist/tab/tabpanel`.

## Arquivos
`historico/interface/app.js` (render por aba; `chartEvolution`/`chartFormats` extraídos de `charts()`, que continua existindo), `historico/interface/redes.css` (novo), `historico/interface/accounts.js` (regiões roláveis agora focáveis, achado do axe em 390 px), `index.html`, tokens de cache `e4-1` em `index/analise/relatorios.html` e nos três testes que fixavam `areas-1`.

## Testes
`tests/browser/redes-abas.browser.cjs` (10 casos: estrutura, conteúdo por aba, seções de conta/público, teclado, filtros preservados, links diretos, Visão geral sem abas, formatos sem total, axe WCAG 2.2 AA e rolagem em 1366 e 390 px). Suíte completa: 327 Node + 175 de navegador (com axe) verdes; 1 teste de token ajustado (`accounts.js`).

## Compatibilidade com a Entrega 2 institucional
Mesclagem de teste da branch `claude/entrega2-integracao-institucional` sobre a E4: sem conflitos, 334 testes Node e testes Python do exportador verdes. O módulo institucional segue **desligado** (`habilitado = false`, não carregado em `index.html`). Pontos de encaixe futuros: selo "institucional" por indicador nos cartões do Resumo e conciliação por `INSTITUCIONAL.conciliar`; incluir `institucional-publico.json` no catálogo antes de ligar (sem 404).

## Correções da revisão do Codex (commit `b47d847`)
- **`#audience`:** é consumido na leitura, removido da URL (vira `aba=audiencia`) e não persiste ao voltar ao Resumo e recarregar. `index.html#audience` abre a Audiência (não a Visão geral) na rede lembrada na sessão, ou Facebook.
- **Stories e filtros incompatíveis:** Instagram T2/2025 + Reel + Stories mostra os 752 registros. Ao entrar em Stories (formato diferente de Story/todos, ou só colaborações) ou em Publicações em destaque (formato Story), o filtro é **suspenso**, um aviso explica e o filtro **volta** ao sair da aba. A URL e a sessão guardam a escolha do usuário; escolha nova feita dentro da aba prevalece; trocar de rede restaura antes de decidir. Testado nas duas redes, em 3 períodos e em todos os formatos.

## Componentes compartilhados com a Análise (commit `f6c0e78`, para revisão conjunta)
- `audiencia.js`: carga única, validação e normalização do retrato de audiência, usada por `audience.js` (análise individual por rede) e `areas.js` (comparação entre redes).
- `abas.css`: visual único das abas (`ui-abas`/`ui-aba`) nas redes e na Análise.
- `app.js`: `formatLabel`, `contarRotulos`, `resumoPorFormato` (sem soma entre formatos; n/d ≠ zero) usados pela aba Formatos e por `areas.js`.
A apresentação continua distinta: redes = leitura de uma rede; Análise = comparação entre redes.

## Conflitos de integração e propostas para o PR #59 (Codex)
(Itens 4 a 6 abaixo foram atendidos no commit de componentes compartilhados.)
1. **Token de cache do `app.js`.** `areas-1` está fixado em três testes e em `analise.html`/`relatorios.html`. A E4 usa `e4-1` nos mesmos arquivos; quem integrar depois precisa reconciliar. *Proposta:* um único token compartilhado (constante lida pelos testes) em vez de valores repetidos.
2. **`app.js` é tocado pelos dois PRs** (`createSource`, `render`, `syncURL`). A E4 foi feita sobre o head do #59, sem conflito hoje; se o #59 mudar `app.js` de novo, avisar para rebasear a E4.
3. **`URLSearchParams.size` em `navegacao.js` (redirecionamento dos atalhos antigos).** Não existe em navegadores mais antigos (Safari < 17, Chrome < 113): `params.size?` seria `undefined` e o filtro iria perdido. *Proposta:* `String(params)` ou `[...params].length`.
4. **Audiência duplicada.** `areas.js` e `audience.js` leem `metricool-audience.json` e montam o painel separadamente. *Proposta:* um único renderizador reaproveitado pelos dois, para evitar divergência.
5. **Formatos nas duas páginas.** A Análise tem "Formatos" entre redes; a E4 tem por rede. *Proposta:* regra única: redes = leitura de uma rede; Análise = comparações entre redes, ambas usando `HistoricalDashboard.metricSum`.
6. **Estilo de abas.** O padrão está em `areas.css` (escopo `#area`) e agora também em `redes.css`. *Proposta:* mover a classe de abas para `shell.css` e usar nas duas.
7. **Base do #59** é `claude/e3-visao-geral`: reapontar para `main` após o merge do #46.

## Ajustes pós-revisão do PR #60

- **Limpar filtros** descarta também qualquer filtro suspenso (`state.suspenso`): Reel/Story não reaparece ao voltar ao Resumo nem após recarregar.
- **Exportação pela aba Stories**: o conteúdo já vem em *Story* (o usuário pode escolher outro), com nota e frase de escopo explícitas ("Será exportado: rede · período · formato · arquivo"). Testes comparam os registros exibidos com CSV e XLSX.
- **Independência das fontes**: `AUDIENCIA.carregar` tem limite de 12 s; a Audiência é carregada sem bloquear Análise estratégica, Relatórios nem as demais abas; indisponibilidade é informada, nunca como zero.
- **Compatibilidade**: `navegacao.js` não usa mais `URLSearchParams.size`; filtros de links legados (`?acao=relatorios`, `#strategic-analysis`) são preservados.
- **Tokens de cache** unificados em `tests/tokens_cache.cjs` (`e4-3`) e verificados por `tests/test_tokens_compartilhados.cjs`.
- Testes: `tests/browser/redes-ajustes.browser.cjs` (16 casos, incluindo axe e Montserrat).
