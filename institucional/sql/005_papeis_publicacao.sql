-- 005: papéis de acesso, decisão explícita de publicação e hierarquia de fontes (semente).
-- Proteção EFETIVA do banco (permissões e gatilhos). Verificações do CLI (ex.: recusa de DSN de produção) são apenas complementares.

do $$ declare r text; begin
  foreach r in array array['inst_publico','inst_importador','inst_homologador','inst_leitor_admin'] loop
    if not exists (select 1 from pg_roles where rolname = r) then execute format('create role %I nologin', r); end if;
  end loop;
end $$;

-- Decisão explícita de publicação: sem linha aqui, nenhum indicador é visível ao público.
create table if not exists inst_hom.publication_decision (
  id bigserial primary key,
  homologation_id bigint not null unique references inst_hom.homologation(id),
  decided_by text not null check (length(trim(decided_by)) > 0),
  decided_at timestamptz not null default now(),
  note text
);
create or replace function inst_hom.check_decision() returns trigger language plpgsql as $$
begin
  if not exists (select 1 from inst_hom.homologation where id = new.homologation_id and institutional_status = 'homologated') then
    raise exception 'Só indicador homologado pode ter publicação decidida';
  end if;
  return new;
end $$;
drop trigger if exists check_decision on inst_hom.publication_decision;
create trigger check_decision before insert on inst_hom.publication_decision for each row execute function inst_hom.check_decision();
do $$ declare t text; begin
  foreach t in array array['inst_hom.publication_decision','inst_core.external_identifier'] loop
    execute format('drop trigger if exists protect_mutation on %s', t);
    execute format('create trigger protect_mutation before update or delete on %s for each row execute function inst_core.block_mutation()', t);
    execute format('drop trigger if exists protect_truncate on %s', t);
    execute format('create trigger protect_truncate before truncate on %s for each statement execute function inst_core.block_mutation()', t);
  end loop;
end $$;

create or replace view inst_hom.public_indicator as
select h.indicator, h.network, h.format, h.period_type, h.period_label, h.value, h.coverage, h.technical_status, h.version, d.decided_at as published_at
from inst_hom.homologation_current h join inst_hom.publication_decision d on d.homologation_id = h.id
where h.institutional_status = 'homologated';

-- Permissões mínimas (revoga tudo de PUBLIC e concede por papel)
revoke all on schema inst_raw, inst_core, inst_hom from public;
revoke all on all tables in schema inst_raw, inst_core, inst_hom from public;
revoke all on all sequences in schema inst_raw, inst_core, inst_hom from public;
revoke all on all functions in schema inst_raw, inst_core, inst_hom from public;

-- público: somente duas visões aprovadas
grant usage on schema inst_core, inst_hom to inst_publico;
grant select on inst_core.public_occurrence to inst_publico;
grant select on inst_hom.public_indicator to inst_publico;

-- importação: escreve nas camadas bruta e tratada; não homologa
grant usage on schema inst_raw, inst_core to inst_importador;
grant select, insert on all tables in schema inst_raw to inst_importador;
grant select, insert on all tables in schema inst_core to inst_importador;
grant update on inst_core.publication, inst_core.occurrence to inst_importador;
grant usage on all sequences in schema inst_raw, inst_core to inst_importador;
grant execute on all functions in schema inst_core to inst_importador;

-- homologação: lê o tratado; escreve só na camada de homologação
grant usage on schema inst_core, inst_hom to inst_homologador;
grant select on all tables in schema inst_core to inst_homologador;
grant select, insert on all tables in schema inst_hom to inst_homologador;
grant usage on all sequences in schema inst_hom to inst_homologador;
grant execute on all functions in schema inst_hom to inst_homologador;
grant execute on function inst_core.log_event(text,text,jsonb,jsonb,text) to inst_homologador;
grant insert on inst_core.audit_log to inst_homologador;
grant usage on sequence inst_core.audit_log_id_seq to inst_homologador;

-- leitura administrativa: tudo, sem escrita
grant usage on schema inst_raw, inst_core, inst_hom to inst_leitor_admin;
grant select on all tables in schema inst_raw, inst_core, inst_hom to inst_leitor_admin;

-- hierarquia de fontes (4 níveis) por indicador e perspectiva; a prioridade considera cobertura, definição, período e granularidade
insert into inst_core.source_hierarchy(indicator, perspective, level, source, criteria)
select i.indicator, i.perspective, s.level, s.source,
  'Prioridade por indicador; usar a fonte de maior nível que cubra o período, com a mesma definição e granularidade. Fonte oficial incompleta não elimina registros válidos de outras fontes.'
from (values
  ('alcance_conta','A_conta_periodo'),('visualizacoes_conta','A_conta_periodo'),('seguidores','A_conta_periodo'),('interacoes_conta','A_conta_periodo'),
  ('inventario_publicacoes','B_conteudos_periodo'),('alcance_conteudo','B_conteudos_periodo'),('visualizacoes_conteudo','B_conteudos_periodo'),
  ('curtidas','B_conteudos_periodo'),('comentarios','B_conteudos_periodo'),('compartilhamentos','B_conteudos_periodo'),('salvamentos','B_conteudos_periodo'),
  ('reacoes_facebook','B_conteudos_periodo'),('stories','B_conteudos_periodo'),('autoria_colaboracao','B_conteudos_periodo')) as i(indicator, perspective)
cross join (values (1,'Meta Insights'),(1,'Meta Graph API'),(2,'Supermetrics'),(2,'Metricool'),(3,'Levantamentos manuais individualizados'),(4,'Relatórios institucionais consolidados anteriormente')) as s(level, source)
on conflict do nothing;
