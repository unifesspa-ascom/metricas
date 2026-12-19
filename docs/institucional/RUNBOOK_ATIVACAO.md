# Roteiro definitivo: backup cifrado e primeira importação histórica

Nenhuma credencial, chave ou DSN deve aparecer em chat, repositório ou log. Segredos são cadastrados só nos campos de Secrets/Variables do GitHub ou no cofre institucional.

## A. Segurança (antes de qualquer dado)
1. Autorizar expressamente a aplicação da 007 (PR de search_path) → Claude/Codex aplica e reexecuta o verificador de segurança (meta: 0 alertas).
2. Decidir sobre os índices de chave estrangeira (recomendado criar antes da importação).

## B. Backup cifrado (PR de backup, depois de mesclado)
Depende de pessoas:
1. Gerar o par de chaves `age` em máquina institucional; guardar a chave **privada** com duas pessoas responsáveis + cópia offline; informar apenas a chave **pública** (`age1…`) na variável `BACKUP_AGE_PUBLIC_KEY`.
2. Criar conta de serviço Google (sem custo), pasta privada institucional no Drive, compartilhá-la só com essa conta; cadastrar `GDRIVE_BACKUP_SA_JSON` e `GDRIVE_BACKUP_FOLDER_ID` como Secrets.
3. Criar login somente leitura no Supabase para backup (via pooler de sessão, IPv4); cadastrar `INST_BACKUP_PGHOST/PGPORT/PGUSER/PGPASSWORD` como Secrets.
4. Executar manualmente o fluxo (`workflow_dispatch`) com `BACKUP_HABILITADO=sim`; conferir arquivo cifrado, manifesto e verificação de integridade.
5. Realizar o teste de restauração (descriptografar com a chave privada e restaurar em banco temporário); aprovar.
6. Só então descomentar o `schedule` (diário) e confirmar alerta de falha por issue.

## C. Primeira importação histórica
Depende de pessoas: autorização expressa; criação do login do importador (papel `inst_importador`) com senha em Secret; confirmação de que o backup (B5) foi aprovado.
Claude executa após autorização: backup imediato pré-importação → importação em lote rastreável (camada bruta privada) → conferência de totais (esperado: 7.413 publicações, 51.369 medições) → aplicação opcional das decisões de duplicidade (arquivo privado, PR de duplicidades) → backup pós-importação → relatório. Homologações e decisões de publicação continuam fora desta etapa.
