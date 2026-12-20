# Sequência de integração #46 → #59 → #60 (plano; nada foi mesclado)

Estado: #46 (`claude/e3-visao-geral` → `main`), #59 (`codex/areas-painel` → `claude/e3-visao-geral`, rascunho), #60 (`claude/e4-redes-abas` → `codex/areas-painel`, rascunho). CI verde nos três.

1. **#46 → main** (merge commit). Antes: confirmar CI verde sobre o `main` atual.
2. **#59**: reapontar a base para `main` (`gh api -X PATCH repos/…/pulls/59 -f base=main`), conferir que o diff contém só a entrega de Análise/Relatórios, CI verde, tirar de rascunho e mesclar (merge commit). Só com autorização.
3. **#60**: reapontar a base para `main`, CI verde, tirar de rascunho e mesclar (merge commit).
4. Depois: atualizar `claude/entrega2-integracao-institucional` com `main` (continua desabilitada, sem importação).

Cuidados:
- Se uma base for apagada ao mesclar, o GitHub fecha o PR dependente; por isso reapontar a base **antes** de apagar a branch.
- Tokens de cache (`?v=e4-3`) vêm de `tests/tokens_cache.cjs`; qualquer alteração de `app.js`, `areas.js`, `audiencia.js` ou `navegacao.js` exige subir o token ali e nas cinco páginas.
- Coletas automáticas (Stories a cada 3 h, diárias etc.): os PRs não tocam coletores, workflows de coleta, `dados/` nem Supabase; as coletas publicadas em `main` entre os passos entram por merge de `main` na branch seguinte, sem conflito esperado.
- Nenhuma migração, importação, agendamento ou publicação faz parte desta sequência.
