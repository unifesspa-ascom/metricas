-- Proteções contra perda, exclusão e sobrescrita silenciosa do histórico.
create or replace function inst_core.log_event(t text, op text, o jsonb, n jsonb, note text) returns void
language sql as $$ insert into inst_core.audit_log(table_name, op, old_row, new_row, note) values (t, op, o, n, note) $$;

-- 1) Camadas imutáveis (bruto, medições, séries diárias, histórico): nada é alterado nem apagado.
create or replace function inst_core.block_mutation() returns trigger language plpgsql as $$
begin
  raise exception 'Tabela %.% é somente inclusão: % bloqueado (use nova versão/evento)', tg_table_schema, tg_table_name, tg_op;
end $$;
do $$ declare t text; begin
  foreach t in array array['inst_raw.import_batch','inst_raw.raw_record','inst_raw.batch_event','inst_core.measurement','inst_core.daily_activity','inst_core.availability_history','inst_core.audit_log'] loop
    execute format('drop trigger if exists protect_mutation on %s', t);
    execute format('create trigger protect_mutation before update or delete on %s for each row execute function inst_core.block_mutation()', t);
    execute format('drop trigger if exists protect_truncate on %s', t);
    execute format('create trigger protect_truncate before truncate on %s for each statement execute function inst_core.block_mutation()', t);
  end loop;
end $$;

-- 2) Publicação: nunca apagada; vazio nunca substitui valor válido; identidade imutável; mudança de disponibilidade exige evidência.
create or replace function inst_core.publication_guard() returns trigger language plpgsql as $$
declare kept text := '';
begin
  if tg_op = 'DELETE' then
    raise exception 'Publicação % não pode ser excluída: preserve o registro e mude o estado de disponibilidade', old.id;
  end if;
  if tg_op = 'INSERT' then return new; end if;
  if new.network is distinct from old.network or new.kind is distinct from old.kind or new.external_id is distinct from old.external_id then
    raise exception 'Identidade da publicação % é imutável', old.id;
  end if;
  -- valores válidos não são substituídos por ausência
  if new.shortcode is null and old.shortcode is not null then new.shortcode := old.shortcode; kept := kept || 'shortcode '; end if;
  if new.permalink is null and old.permalink is not null then new.permalink := old.permalink; kept := kept || 'permalink '; end if;
  if new.format is null and old.format is not null then new.format := old.format; kept := kept || 'format '; end if;
  if new.published_at_original is null and old.published_at_original is not null then
    new.published_at_original := old.published_at_original; new.origin_tz := old.origin_tz; new.published_at_utc := old.published_at_utc;
    new.published_at_belem := old.published_at_belem; new.published_date_belem := old.published_date_belem; new.time_basis := old.time_basis; kept := kept || 'published_at '; end if;
  if new.collaborator is null and old.collaborator is not null then new.collaborator := old.collaborator; kept := kept || 'collaborator '; end if;
  if new.first_seen_at > old.first_seen_at then new.first_seen_at := old.first_seen_at; end if;
  if new.last_seen_at < old.last_seen_at then new.last_seen_at := old.last_seen_at; end if;
  if new.comments_state = 'unknown' and old.comments_state <> 'unknown' then new.comments_state := old.comments_state; new.comments_observed_at := old.comments_observed_at; kept := kept || 'comments_state '; end if;
  if new.authorship_class = 'unconfirmed' and old.authorship_class <> 'unconfirmed' then new.authorship_class := old.authorship_class; kept := kept || 'authorship_class '; end if;
  if kept <> '' then
    perform inst_core.log_event('publication','keep_old', to_jsonb(old), to_jsonb(new), 'valor vazio não substituiu valor existente: ' || kept);
  end if;
  -- disponibilidade
  if new.availability_state is distinct from old.availability_state then
    if new.availability_evidence is null or new.availability_evidence = '' then
      raise exception 'Mudança de disponibilidade da publicação % exige evidência registrada', old.id;
    end if;
    if new.availability_state in ('archived','deleted','collab_ended') and new.availability_reason is null then
      raise exception 'Estado % exige motivo registrado', new.availability_state;
    end if;
    new.availability_changed_at := coalesce(new.availability_changed_at, now());
    insert into inst_core.availability_history(publication_id, state, changed_at, reason, evidence, source)
    values (old.id, new.availability_state, new.availability_changed_at, new.availability_reason, new.availability_evidence, new.origin);
  else
    new.availability_changed_at := old.availability_changed_at;
  end if;
  return new;
end $$;
drop trigger if exists publication_guard on inst_core.publication;
create trigger publication_guard before insert or update or delete on inst_core.publication for each row execute function inst_core.publication_guard();
-- histórico inicial de disponibilidade nasce no AFTER INSERT
create or replace function inst_core.publication_after_insert() returns trigger language plpgsql as $$
begin
  insert into inst_core.availability_history(publication_id, state, changed_at, reason, evidence, source)
  values (new.id, new.availability_state, coalesce(new.availability_changed_at, now()), 'primeira identificação', new.availability_evidence, new.origin);
  return new;
end $$;
drop trigger if exists publication_after_insert on inst_core.publication;
create trigger publication_after_insert after insert on inst_core.publication for each row execute function inst_core.publication_after_insert();

create or replace function inst_core.block_truncate_pub() returns trigger language plpgsql as $$
begin raise exception 'TRUNCATE bloqueado em inst_core.publication'; end $$;
drop trigger if exists publication_no_truncate on inst_core.publication;
create trigger publication_no_truncate before truncate on inst_core.publication for each statement execute function inst_core.block_truncate_pub();

-- 3) Ocorrências: toda alteração/remoção fica auditada.
create or replace function inst_core.audit_generic() returns trigger language plpgsql as $$
begin
  if tg_op = 'DELETE' then perform inst_core.log_event(tg_table_name,'delete',to_jsonb(old),null,null); return old;
  elsif tg_op = 'UPDATE' then perform inst_core.log_event(tg_table_name,'update',to_jsonb(old),to_jsonb(new),null); return new;
  else perform inst_core.log_event(tg_table_name,'insert',null,to_jsonb(new),null); return new; end if;
end $$;
drop trigger if exists occurrence_audit on inst_core.occurrence;
create trigger occurrence_audit after insert or update or delete on inst_core.occurrence for each row execute function inst_core.audit_generic();

-- 4) Homologação: registro homologado e períodos fechados são imutáveis; mudança = retificação (nova versão).
create or replace function inst_hom.hom_guard() returns trigger language plpgsql as $$
begin
  if tg_op = 'DELETE' then raise exception 'Registro de homologação não pode ser excluído; retifique'; end if;
  if tg_op = 'UPDATE' then
    if old.institutional_status = 'homologated' then raise exception 'Valor homologado é imutável: use inst_hom.rectify()'; end if;
    return new;
  end if;
  -- INSERT
  if new.supersedes_id is null and exists (select 1 from inst_hom.period_closure c where c.period_type = new.period_type and c.period_label = new.period_label) then
    raise exception 'Período % % está fechado: somente retificação é permitida', new.period_type, new.period_label;
  end if;
  return new;
end $$;
drop trigger if exists hom_guard on inst_hom.homologation;
create trigger hom_guard before insert or update or delete on inst_hom.homologation for each row execute function inst_hom.hom_guard();

create or replace function inst_hom.block_mutation() returns trigger language plpgsql as $$
begin raise exception 'Tabela inst_hom.% é somente inclusão', tg_table_name; end $$;
drop trigger if exists rect_protect on inst_hom.rectification;
create trigger rect_protect before update or delete on inst_hom.rectification for each row execute function inst_hom.block_mutation();
drop trigger if exists closure_protect on inst_hom.period_closure;
create trigger closure_protect before update or delete on inst_hom.period_closure for each row execute function inst_hom.block_mutation();

create or replace function inst_hom.rectify(old_id bigint, new_value numeric, reason text, requested_by text, approved_by text, new_status text default 'homologated')
returns bigint language plpgsql as $$
declare o inst_hom.homologation; nid bigint;
begin
  select * into o from inst_hom.homologation where id = old_id;
  if not found then raise exception 'Homologação % inexistente', old_id; end if;
  if reason is null or reason = '' then raise exception 'Retificação exige justificativa'; end if;
  if approved_by is null then raise exception 'Retificação exige aprovador'; end if;
  insert into inst_hom.homologation(indicator, network, format, period_type, period_label, value, coverage, technical_status, institutional_status,
      source, reference_date, extracted_at, justification, approved_by, approved_at, version, supersedes_id)
  values (o.indicator, o.network, o.format, o.period_type, o.period_label, new_value, o.coverage, o.technical_status, new_status,
      o.source, o.reference_date, now(), reason, approved_by, now(), o.version + 1, o.id)
  returning id into nid;
  insert into inst_hom.rectification(old_id, new_id, reason, requested_by, approved_by) values (o.id, nid, reason, requested_by, approved_by);
  return nid;
end $$;

-- 5) Visões: última medição válida e série diária sem substituir válido por vazio.
drop view if exists inst_core.last_valid_measurement;
create view inst_core.last_valid_measurement as
select distinct on (publication_id, metric) publication_id, metric, value, observed_at, source
from inst_core.measurement where availability = 'observed'
order by publication_id, metric, observed_at desc;

create or replace view inst_core.daily_activity_current as
select distinct on (network, activity_date, metric) network, activity_date, metric, value, source, batch_id, id
from inst_core.daily_activity where availability = 'observed'
order by network, activity_date, metric, id desc;

create or replace view inst_hom.homologation_current as
select h.* from inst_hom.homologation h
where not exists (select 1 from inst_hom.homologation n where n.supersedes_id = h.id);

-- 6) Privacidade: camada bruta e administrativa fechada; público lê apenas visões aprovadas.
do $$ declare r text; begin
  foreach r in array array['anon','authenticated'] loop
    if exists (select 1 from pg_roles where rolname = r) then
      execute format('revoke all on schema inst_raw, inst_core, inst_hom from %I', r);
      execute format('revoke all on all tables in schema inst_raw, inst_core, inst_hom from %I', r);
    end if;
  end loop;
end $$;
-- Visão pública mínima: apenas ocorrências públicas.
create or replace view inst_core.public_occurrence as
select title, category, start_date, end_date, dates_status, networks, indicators, description, confirmation
from inst_core.occurrence where visibility = 'public' and confirmation in ('confirmed','documented');
