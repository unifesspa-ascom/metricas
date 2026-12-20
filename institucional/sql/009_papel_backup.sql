-- 009: papel inst_backup, EXCLUSIVAMENTE de leitura, com o mínimo necessário para o pg_dump dos esquemas inst_*.
-- Sem login e sem senha: o login de backup será criado à parte, com segredo fora do repositório, e herdará este papel.
-- pg_dump precisa de: USAGE nos esquemas, SELECT nas tabelas (inclui as de auditoria e a camada bruta) e SELECT nas sequências.
-- Nada de INSERT/UPDATE/DELETE/TRUNCATE/REFERENCES/TRIGGER, nem EXECUTE nas funções, nem BYPASSRLS/CREATEROLE/CREATEDB.

do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'inst_backup') then
    create role inst_backup nologin nosuperuser nocreatedb nocreaterole noinherit noreplication nobypassrls;
  end if;
end $$;

grant usage on schema inst_raw, inst_core, inst_hom to inst_backup;
grant select on all tables in schema inst_raw, inst_core, inst_hom to inst_backup;
grant select on all sequences in schema inst_raw, inst_core, inst_hom to inst_backup;

-- Objetos criados por migrações futuras (executadas pelo mesmo dono) já nascem legíveis pelo backup.
alter default privileges in schema inst_raw, inst_core, inst_hom grant select on tables to inst_backup;
alter default privileges in schema inst_raw, inst_core, inst_hom grant select on sequences to inst_backup;
