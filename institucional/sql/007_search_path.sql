-- 007: fixa search_path das funções inst_* (advisor function_search_path_mutable).
-- Não altera corpo, resultado, volatilidade nem privilégios; apenas ALTER FUNCTION ... SET search_path.
-- Idempotente e deve rodar por último: create or replace em 002/004/005/006 zera a configuração.
-- pg_temp por último impede que objetos temporários sombreiem objetos do esquema.
do $$
declare f record;
begin
  for f in
    select p.oid::regprocedure as sig
    from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where n.nspname in ('inst_raw','inst_core','inst_hom') and p.prokind = 'f'
  loop
    execute format('alter function %s set search_path = pg_catalog, inst_core, inst_hom, inst_raw, pg_temp', f.sig);
  end loop;
end $$;
