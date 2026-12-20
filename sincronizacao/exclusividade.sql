-- Etapa independente, somente após pausar o gravador antigo e obter autorização.
BEGIN;
SET LOCAL lock_timeout = '5s';
CREATE FUNCTION public.resumos_exigir_gravador() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog AS $$
BEGIN
  IF current_user <> 'metricas_sync' OR TG_OP NOT IN ('INSERT', 'UPDATE') THEN
    RAISE EXCEPTION 'Gravação de resumos bloqueada' USING ERRCODE = '42501';
  END IF;
  RETURN NULL; -- gatilho por instrução
END;
$$;
REVOKE ALL ON FUNCTION public.resumos_exigir_gravador() FROM PUBLIC;
DO $$
DECLARE tab text;
BEGIN
  FOREACH tab IN ARRAY ARRAY['metricas_stories_resumos','metricas_facebook_stories_resumos','metricas_rgi_resumos']
  LOOP
    EXECUTE format('CREATE TRIGGER resumos_gravador BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON public.%I FOR EACH STATEMENT EXECUTE FUNCTION public.resumos_exigir_gravador()',tab);
  END LOOP;
END;
$$;
COMMIT;
