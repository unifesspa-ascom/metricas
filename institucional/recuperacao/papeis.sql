-- Reconstrução dos papéis ANTES de pg_restore (o dump guarda as permissões, mas não cria papéis nem senhas).
-- Os papéis são nologin e sem senha; logins de importação/backup são criados à parte, com segredos fora do repositório.
do $$ declare r text; begin
  foreach r in array array['inst_publico','inst_importador','inst_homologador','inst_leitor_admin','inst_backup'] loop
    if not exists (select 1 from pg_roles where rolname = r) then execute format('create role %I nologin', r); end if;
  end loop;
end $$;
alter role inst_backup noinherit;
