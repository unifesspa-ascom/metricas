# Backup institucional (preparado, NÃO ativado)

Implementação: `institucional/backup.py`, comando `python -m institucional backup`, workflow `.github/workflows/institucional-backup.yml` (apenas manual; agendamento comentado; só roda com a Variable `BACKUP_HABILITADO=sim`). Nenhuma credencial é cadastrada por este repositório.

## Política

| Item | Valor |
|---|---|
| Frequência | Diária (após ativação) |
| Retenção | 30 diárias + 1 por mês nos 12 meses mais recentes |
| Conteúdo | `pg_dump -Fc` dos schemas `inst_raw`, `inst_core`, `inst_hom` |
| Criptografia | `age`, **antes** do envio, só com a chave **pública** |
| Destino | Pasta privada do Google Drive institucional |
| Integridade | Dump verificado com `pg_restore -l` antes de criptografar; manifesto com SHA-256 e tamanho; conferência do arquivo no destino |
| Alerta | Issue automática no GitHub em falha e quando o backup mais recente tiver mais de 36 h (independe de qualquer sessão do Claude) |
| Teste de restauração | Trimestral (e antes da primeira importação real), seguindo o ensaio automatizado em `tests/test_institucional_backup.py` |

## Solução mais simples e segura para a guarda da chave

- A chave de recuperação é um par `age` gerado **pela instituição** (nunca por Claude nem por automação): `age-keygen -o chave.txt`.
- Só a linha `age1…` (pública) vai para a Variable `BACKUP_AGE_PUBLIC_KEY`. A chave **privada** nunca entra no GitHub, no Drive de backups nem em conversa.
- Guarda da privada: gerenciador de senhas institucional com acesso de dois responsáveis (titular e substituto) + uma cópia impressa/offline em cofre da Ascom. Perder a chave privada = backups irrecuperáveis; por isso a segunda cópia.
- Teste: restaurar um backup recente com a chave privada em máquina isolada antes de ativar o agendamento.

## Autenticação do upload ao Drive

Opção recomendada: **conta de serviço do Google** dedicada, **sem permissões em nenhum outro lugar**, com a pasta de backups compartilhada como Editor somente com ela. A pasta fica restrita (sem link público). A chave JSON da conta vai apenas para o Secret `GDRIVE_BACKUP_SA_JSON`, e o ID da pasta para `GDRIVE_BACKUP_FOLDER_ID`. Alternativa mais fraca: OAuth de usuário (expira e depende de uma pessoa). O envio e a retenção usam `rclone`.

## Banco: usuário de leitura e conexão

- Criar um login dedicado de **somente leitura** para o backup (procedimento no painel do Supabase/SQL do responsável; não aplicado agora).
- No plano gratuito a conexão direta é IPv6; os runners do GitHub são IPv4. Usar o **Session pooler** (porta 5432) nos Secrets `INST_BACKUP_PGHOST/PORT/USER/PASSWORD`.
- Sem backups baixáveis no plano gratuito, este backup externo é a única cópia fora do projeto.

## O que depende de pessoas

1. Gerar o par `age` e guardar a privada (dois responsáveis).
2. Criar a conta de serviço, a pasta privada e o compartilhamento.
3. Cadastrar Secrets/Variables (nunca em chat).
4. Aprovar o ensaio de restauração e então definir `BACKUP_HABILITADO=sim` e descomentar o `schedule`.

## Reversão da estrutura (não executar sem autorização expressa)

Em projeto institucional ainda sem dados: remover os schemas `inst_raw`, `inst_core`, `inst_hom` e os papéis `inst_publico`, `inst_importador`, `inst_homologador`, `inst_leitor_admin`. Com dados, primeiro um backup verificado. O projeto do Clipping nunca é alvo.
