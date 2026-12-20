# Redução de permissões de escrita nos workflows (Fase 0, item 0.4)

Escopo: `update-account-observations.yml` e `catalogo.yml`. Nenhuma credencial, ruleset, Environment, automação externa,
Supabase, backup, painel ou sincronização foi alterado. Frequência e orçamento de requisições à Meta não mudaram.

## Antes × depois (permissões efetivas)

| Workflow | Job | Antes | Depois |
|---|---|---|---|
| Observações de conta Meta | único (`observe`): coletava com segredos da Meta **e** publicava | `contents: write` no workflow; segredos Meta e escrita no mesmo job | — |
| | `coletar` | — | `contents: read`; segredos Meta; **sem escrita**, sem `GITHUB_TOKEN` de escrita; só entrega `candidate.json` (artefato, 3 dias) |
| | `publicar` | — | `contents: write`; **sem segredos Meta**; recebe só o artefato, revalida e publica só `dados/contas.json` |
| Catálogo de fontes | único (`catalogo`): gerava e publicava | `contents: write` + `actions: read` no workflow | — |
| | `gerar` | — | `contents: read` + `actions: read`; sem escrita; entrega só `catalogo.json` |
| | `publicar` | — | `contents: write`; não executa o gerador nem lê execuções; valida o artefato e publica só `historico/data/catalogo.json` |

Ambos agora têm `permissions: {}` no nível do workflow e `persist-credentials: false` em todos os checkouts; a credencial de
escrita existe apenas no passo de `git push` do job publicador.

## Controles preservados
- Guardas de escopo: o commit só toca `dados/contas.json` (índice temporário + `commit_scope`) / só `catalogo.json`.
- Proteção contra sobrescrita: histórico anterior preservado como prefixo, no máximo uma observação nova, data == hoje (BRT),
  `remote_account_changed`, árvore limpa.
- Concorrência (`account-observation`, `catalogo`; `cancel-in-progress: false`), gatilhos, cron e testes offline.
- Uma observação por dia: se já existe observação do dia, `collect` não faz requisições, não gera candidato e `publicar` nem executa.

## Arquivos intermediários
`account_observations.py inspect` (coleta e publicação) e `catalogo_artefato.py validar` aceitam apenas o arquivo esperado,
com tamanho limitado, esquema válido, sem URLs, `access_token`, `Bearer`, tokens `EAA…`/`ghp_`, textos longos nem o valor
do segredo da Meta. As mensagens de erro não reproduzem conteúdo.

## Riscos
- Falha no publicador não perde a coleta do dia: o artefato fica 3 dias; "Re-run failed jobs" republica **sem nova requisição à Meta**.
- Reexecutar o workflow inteiro no mesmo dia, depois de a observação ter sido publicada, não consome requisições (skip) — regra preservada.
- Atores com acesso de escrita ao repositório continuam podendo alterar workflows (isso é a Fase 0.5–0.7, fora deste PR).
- Artefatos de Actions são legíveis por quem tem leitura do repositório público: por isso só contêm dados já públicos no repositório e são validados.

## Reversão
Reverter o commit de merge deste PR restaura os workflows de job único. Não há dados, esquemas ou segredos a desfazer.

## Gatilhos decorrentes do merge
- `update-account-observations.yml`, `scripts/account_observations.py` e `tests/…` estão nos caminhos de push do próprio workflow:
  **o merge dispara uma execução**. Se a observação do dia já existir, é skip sem requisições; se não, coleta real (14 requisições).
  Recomenda-se mesclar depois da observação do dia (após ~10h47 BRT) e fora do congelamento de 31/12 a 07/01.
- `catalogo.yml` não está nos seus próprios caminhos de push e `gerar_catalogo.py` não foi alterado: o merge não o dispara
  diretamente (próxima execução: cron, ou `workflow_run` das coletas).
- Commits do publicador usam `GITHUB_TOKEN` e não disparam outros workflows; o Pages é reconstruído normalmente.
