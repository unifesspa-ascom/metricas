# Migração 009 — papel `inst_backup` (proposta, não aplicada)

Papel **sem login e sem senha**, exclusivamente de leitura, com o mínimo para o `pg_dump` dos esquemas `inst_raw`, `inst_core` e `inst_hom`:
`USAGE` nos esquemas, `SELECT` nas tabelas e `SELECT` nas sequências (necessário para gravar o valor atual das sequências no dump). Sem `INSERT/UPDATE/DELETE/TRUNCATE/REFERENCES/TRIGGER`, sem `EXECUTE` em funções, sem `CREATEROLE/CREATEDB/BYPASSRLS/SUPERUSER`, `NOINHERIT`.
`alter default privileges` garante que tabelas e sequências criadas por migrações futuras já nasçam legíveis pelo backup.

O login de backup (a criar depois, com segredo fora do repositório) deverá ser membro de `inst_backup` com herança.

Testes (`tests/test_institucional_papel_backup.py`): atributos do papel; leitura de todas as tabelas/sequências e nenhuma escrita; 13 tentativas de alterar/excluir/truncar/homologar/criar/alterar estrutura são recusadas; leitura da camada bruta; idempotência; execução real do `pg_dump` por um login que herda o papel. O CI executa a suíte institucional em PostgreSQL 17 (job `postgres17`), a mesma versão principal do Supabase; localmente só há PostgreSQL 16.

**Estado:** não aplicada; depende de autorização posterior.
