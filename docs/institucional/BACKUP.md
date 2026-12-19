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

## Autenticação do envio ao Drive (revisada)

**Problema confirmado:** contas de serviço do Google não têm cota própria de armazenamento e não podem ser donas de arquivos em pasta comum do Meu Drive (erro 403 `storageQuotaExceeded`); o caminho documentado é gravar em **Drive compartilhado** (ou agir em nome de um usuário). Ver [guia de Drives compartilhados](https://developers.google.com/workspace/drive/api/guides/about-shareddrives), [ajuda de administradores](https://support.google.com/a/answer/2490100) e o [relato de erro típico](https://fivetran.com/docs/activations/destinations/available-destinations/google-drive/troubleshooting/service-accounts-storage-quota). A solução anterior (conta de serviço Editor em pasta privada comum) **não funciona** e foi retirada.

| Opção | Viável? | Segurança | Manutenção | Custo |
|---|---|---|---|---|
| A. Conta de serviço em **Drive compartilhado** institucional | Só se a Unifesspa/Ascom tiver Google Workspace com Drives compartilhados e um administrador que crie um e adicione a conta de serviço | Melhor: papéis separados (ver abaixo); chave JSON não expira nem depende de pessoa | Baixa | Já incluído no Workspace |
| B. **OAuth** de conta institucional dedicada (ex.: backup.ascom@…), refresh token | Sim, inclusive sem Workspace (usa a cota 15 GB da conta dedicada) | Médio: o refresh token em Secret permite apagar o que o app criou; usar escopo restrito `drive.file` (só vê arquivos criados pelo próprio app) e conta sem outras permissões | Média: a conta precisa de 2FA e o token pode ser revogado/expirar; em app **externo em modo "Teste" o refresh token expira em 7 dias**, então é preciso publicar o app ("Em produção") ou usar tipo **Interno** do Workspace (comportamento a confirmar no console, relatos divergem) — [produção e expiração](https://developers.google.com/identity/protocols/oauth2/production-readiness/overview) | Gratuito |
| C. Workspace institucional com delegação em todo o domínio (conta de serviço personificando um usuário) | Possível, mas exige superadministrador e dá poder amplo | Pior: delegação de domínio é privilégio grande para um simples backup | Alta | — |
| D. Armazenamento gratuito alternativo (ex.: Backblaze B2, 10 GB gratuitos a confirmar na página de preços) | Sim | Boa: chave de aplicação restrita a um bucket, com permissão de gravar mas **sem** `deleteFiles` ([capacidades de chave](https://www.backblaze.com/docs/cloud-storage-application-key-capabilities)); o backup já é cifrado | Baixa | Gratuito dentro da franquia; exige cadastro (verificar se pede cartão) |

**Recomendação para a Ascom:** (1) se existir Workspace com Drive compartilhado, usar a **A** — a mais simples e sustentável; (2) se não existir, usar a **D** (conta dedicada, chave só de envio) ou, se for obrigatório ficar no Google, a **B** com conta dedicada e escopo `drive.file`. A decisão depende de saber qual dessas contas a instituição possui (ver pendências).

**Separação de poderes (resposta a "uma credencial comprometida apagaria todos os backups?"):** no Drive compartilhado, o papel **Colaborador** envia e edita, mas **não apaga**; apagar exige **Gerente de conteúdo** ([papéis](https://developers.google.com/workspace/drive/api/guides/ref-roles)). Por isso o workflow diário usa uma credencial de **envio** sem poder de exclusão; a retenção roda em workflow **separado**, manual, num Environment do GitHub que exige **aprovação de um revisor** e guarda a única credencial com poder de apagar. Itens apagados vão para a lixeira do Drive (recuperáveis por 30 dias). Se a opção D for usada, a chave de envio não tem `deleteFiles`.

## Verificações pedidas

| Pergunta | Resultado |
|---|---|
| Cobre esquemas, dados, sequências, funções, views, gatilhos? | Sim: `pg_dump -Fc` dos três esquemas inclui definições, dados, valores de sequência, funções (com `search_path`), views e gatilhos. |
| Permissões e papéis? | **Lacuna corrigida:** o dump anterior usava `--no-privileges`; agora as permissões (GRANT/REVOKE) vão no dump. Papéis nunca entram em `pg_dump`; a reconstrução é: (1) `institucional/recuperacao/papeis.sql` cria os 4 papéis (nologin, sem senha), (2) `pg_restore --no-owner`. Senhas de logins (importador, backup) são recriadas pelo responsável, fora do repositório. O ensaio automatizado compara permissões, funções e gatilhos entre o banco original e o restaurado. |
| Falha de envio impede exclusão dos anteriores? | Sim: o envio não apaga nada; a exclusão está em outro workflow e `plano_remocao` devolve lista vazia se o arquivo novo não estiver no destino ou não tiver sido conferido. |
| Retenção só após integridade do arquivo remoto? | Sim: `rclone check --download` no job de envio e, antes de apagar, o workflow de retenção compara o tamanho remoto com o manifesto. Máximo de 5 remoções por execução. |
| Credencial comprometida apaga tudo? | Não a de envio (sem poder de exclusão). A de retenção fica em Environment com aprovação; ainda assim a lixeira do Drive guarda 30 dias. |
| Alerta de desatualizado funciona se o backup não roda? | **Lacuna corrigida:** antes o alerta dependia do job de backup (`needs`). Agora é workflow próprio (`institucional-backup-frescor.yml`), sem dependência, e alerta também se não conseguir ler o Drive. Observação: agendamentos do GitHub são desligados após 60 dias sem atividade no repositório; o alerta de frescor deve ser verificado e, se desejado, um segundo alerta externo (ex.: e-mail do próprio Drive/monitor gratuito) é recomendável. |
| Compatibilidade com PostgreSQL 17? | O Supabase usa 17.12; o workflow instala `postgresql-client-17` (o `pg_dump` recusa servidor mais novo que ele) e imprime a versão. O ensaio local usa Postgres 16 por limitação do ambiente de teste; **o primeiro ensaio real de restauração deve usar PostgreSQL 17.** |

## Banco: usuário de leitura e conexão

- Criar um login dedicado de **somente leitura** para o backup. Atenção: o `pg_dump` precisa de `SELECT` em todas as tabelas dos três esquemas **e** de `SELECT` nas sequências; os papéis atuais não cobrem isso (o leitor administrativo não lê sequências). Será proposta uma migração própria (009) com o papel `inst_backup`; não aplicada.
- No plano gratuito a conexão direta é IPv6; os runners do GitHub são IPv4. Usar o **Session pooler** (porta 5432) nos Secrets `INST_BACKUP_PGHOST/PORT/USER/PASSWORD`.
- Sem backups baixáveis no plano gratuito, este backup externo é a única cópia fora do projeto.

## O que depende de pessoas

1. Gerar o par `age` e guardar a privada (dois responsáveis).
2. Informar qual destino a instituição possui (Drive compartilhado do Workspace, conta dedicada ou armazenamento alternativo) e criar a credencial de envio e, separada, a de retenção.
3. Cadastrar Secrets/Variables (nunca em chat).
4. Aprovar o ensaio de restauração e então definir `BACKUP_HABILITADO=sim` e descomentar o `schedule`.

## Reversão da estrutura (não executar sem autorização expressa)

Em projeto institucional ainda sem dados: remover os schemas `inst_raw`, `inst_core`, `inst_hom` e os papéis `inst_publico`, `inst_importador`, `inst_homologador`, `inst_leitor_admin`. Com dados, primeiro um backup verificado. O projeto do Clipping nunca é alvo.
