# metricas-backup (repositório PRIVADO e independente)

Guarda os backups **criptografados** do banco institucional de métricas da Ascom/Unifesspa (esquemas `inst_raw`, `inst_core`, `inst_hom` do projeto Supabase `metricas-unifesspa`). Não tem relação com o Clipping nem com o `clipping-backup`: chaves, segredos e histórico são próprios.

## Como funciona
| O quê | Onde | Retenção |
|---|---|---|
| Backup **diário** criptografado + manifesto SHA-256 | Artefato privado do GitHub Actions (`backup-diario`) | **30 dias** (apaga sozinho) |
| Backup **mensal** criptografado + manifesto | Pasta `mensal/` deste repositório (Git) | Permanente (1 arquivo por mês) |
| Segunda cópia mensal | Google Drive pessoal da responsável, por transferência manual | Permanente |

Cada backup diário só é aceito depois de: (1) `pg_dump` pelo login somente leitura `inst_backup`; (2) **restauração de prova** em banco temporário PostgreSQL 17 com comparação de dados, funções, permissões, índices, sequências e gatilhos; (3) criptografia só com a **chave pública** `age`; (4) conferência do arquivo contra o manifesto. O mensal é registrado por qualquer execução válida do mês, **sem duplicar**; se o dia 1 falhar, o próximo dia válido recupera.

## Segurança
- Workflows só têm `workflow_dispatch` (e `schedule` quando autorizado): **nunca** `pull_request`/`push`. PRs e contribuições externas não alcançam segredos.
- Segredos do banco são **segredos de repositório** (o plano gratuito não oferece Environments em repositório privado) e só o job `diario` os usa, que só executa na branch `main` deste repositório. Compensações: login do banco **somente leitura**, repositório privado, sem forks e **sem colaboradores com permissão de escrita** (quem tem escrita poderia criar uma branch com workflow alterado e ler os segredos). O job `mensal` não tem segredos; o monitor não tem segredos.
- Permissões mínimas por job; ações externas fixadas por SHA; o código de backup é obtido do repositório público `metricas` num **commit fixado** (`CODIGO_METRICAS_SHA`), revisado antes de cada atualização.
- A **chave privada de recuperação nunca** entra aqui, nos logs ou nos arquivos de backup.

## Estado
Tudo **desativado**: `BACKUP_HABILITADO` ausente e `schedule` comentado. Ativação: ver `docs/institucional/ROTEIRO_USUARIA.md` no repositório `metricas`.
Recuperação: ver `RECUPERACAO.md`. Ferramenta para gerar a chave: `ferramentas/gerar-chave-age.html` (funciona offline).
