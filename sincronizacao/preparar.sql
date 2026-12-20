-- Somente no projeto legado, após autorização, backup e revisão dos acessos.
-- O login dedicado deve existir. Não há senha neste arquivo.
BEGIN;
GRANT USAGE ON SCHEMA public TO metricas_sync;
DO $setup$
DECLARE
  tab text;
  janela text := $where$ano >= 2025 AND
    (ano = extract(year from now() at time zone 'America/Belem') OR
     (ano = extract(year from now() at time zone 'America/Belem') - 1 AND
      extract(doy from now() at time zone 'America/Belem') <= 7))$where$;
BEGIN
  FOREACH tab IN ARRAY ARRAY['metricas_stories_resumos','metricas_facebook_stories_resumos','metricas_rgi_resumos']
  LOOP
    IF NOT (SELECT relrowsecurity FROM pg_class WHERE oid=format('public.%I',tab)::regclass) THEN
      RAISE EXCEPTION 'RLS necessária';
    END IF;
    EXECUTE format('ALTER TABLE public.%I ADD COLUMN alterado_em timestamptz',tab);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE(resumo,sincronizado_em,alterado_em) ON public.%I TO metricas_sync',tab);
    EXECUTE format('CREATE POLICY sync_ler ON public.%I FOR SELECT TO metricas_sync USING (ano >= 2025)',tab);
    EXECUTE format('CREATE POLICY sync_inserir ON public.%I FOR INSERT TO metricas_sync WITH CHECK (%s)',tab,janela);
    EXECUTE format('CREATE POLICY sync_atualizar ON public.%I FOR UPDATE TO metricas_sync USING (%s) WITH CHECK (%s)',tab,janela,janela);
  END LOOP;
END
$setup$;
COMMIT;
