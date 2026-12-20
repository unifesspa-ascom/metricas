-- Apenas para reversão autorizada, com o fluxo novo parado e login bloqueado.
BEGIN;
SET LOCAL lock_timeout = '5s';
DROP TRIGGER resumos_gravador ON public.metricas_stories_resumos;
DROP TRIGGER resumos_gravador ON public.metricas_facebook_stories_resumos;
DROP TRIGGER resumos_gravador ON public.metricas_rgi_resumos;
DROP FUNCTION public.resumos_exigir_gravador();
COMMIT;
