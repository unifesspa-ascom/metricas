# Recuperação (perda do Supabase ou de dados)

Pré-requisitos: a **chave secreta** `age` (com a responsável ou a substituta), um servidor PostgreSQL **17** de destino (novo projeto Supabase ou local) e um arquivo `inst-AAAAMMDDTHHMMSSZ.dump.age` (artefato diário, até 30 dias) ou `mensal/inst-AAAAMM.dump.age`. Procedimento técnico: pessoa de TI/Claude/Codex em máquina confiável; **a chave secreta não vai para chat, GitHub nem logs**.

1. Conferir integridade (sem chave): `sha256sum arquivo.dump.age` e comparar com `sha256_criptografado` do `.json` correspondente.
2. Descriptografar localmente: `age -d -i /caminho/seguro/chave-secreta-backup.txt -o restaurar.dump arquivo.dump.age`. Apagar `restaurar.dump` ao final.
3. No servidor de destino (vazio), recriar os papéis: executar `institucional/recuperacao/papeis.sql` (do repositório público `metricas`). Papéis são `nologin` e sem senha; **logins e senhas são recriados à parte**.
4. Restaurar: `pg_restore --no-owner -d "<destino>" restaurar.dump`. O dump contém esquemas, tabelas, dados, sequências, funções (com `search_path`), views, gatilhos, índices e permissões (`GRANT`).
5. Validar: contagens por tabela, `select count(*) from inst_core.publication`, e testar as proteções (alterar uma medição e excluir uma publicação devem ser recusados).
6. Só então apontar o painel/rotinas para o novo banco. Nunca restaurar sobre produção sem backup do estado atual.

O ensaio automatizado (`tests/test_institucional_backup.py` do repositório `metricas`) executa exatamente estes passos em bancos temporários com chaves de teste e é rodado em PostgreSQL 17 no CI.
