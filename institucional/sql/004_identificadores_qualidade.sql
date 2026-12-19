-- 004: identificadores externos, qualidade de medições, hierarquia de fontes.
-- Aditivo e idempotente. Nada é removido; identificadores originais são sempre preservados.

-- Contas/páginas institucionais conhecidas (equivalência de IDs só é permitida dentro delas)
create table if not exists inst_core.account (
  network text not null check (network in ('facebook','instagram')),
  account_id text not null,
  label text,
  institutional boolean not null default true,
  primary key (network, account_id)
);
insert into inst_core.account(network, account_id, label) values ('facebook','447748898661292','Página institucional do Facebook (prefixo de IDs da Graph API)')
  on conflict do nothing;

-- Correspondência entre a publicação institucional e todos os identificadores externos vistos
create table if not exists inst_core.external_identifier (
  id bigserial primary key,
  publication_id bigint not null references inst_core.publication(id),
  network text not null,
  source text not null,
  entity_type text not null default 'post',          -- post | reel | story | media
  raw_id text not null,                              -- exatamente como veio da fonte
  account_id text,                                   -- prefixo de página/conta, quando existir no ID bruto
  post_id text,                                      -- parte da publicação, sem o prefixo
  created_at timestamptz not null default now(),
  unique (network, source, entity_type, raw_id)
);
create index if not exists external_identifier_pub_idx on inst_core.external_identifier (publication_id);
create index if not exists external_identifier_raw_idx on inst_core.external_identifier (network, raw_id);

-- Qualidade e estados adicionais da medição (bruto preservado em raw_token)
alter table inst_core.measurement drop constraint if exists measurement_availability_check;
alter table inst_core.measurement add constraint measurement_availability_check
  check (availability in ('observed','unavailable','not_collected','collection_error','unsupported'));
alter table inst_core.measurement add column if not exists quality text not null default 'confirmed';
alter table inst_core.measurement drop constraint if exists measurement_quality_check;
alter table inst_core.measurement add constraint measurement_quality_check
  check (quality in ('confirmed','zero_under_investigation'));

-- Hierarquia de fontes por indicador (perspectiva A = conta no período; B = conteúdos publicados no período)
create table if not exists inst_core.source_hierarchy (
  id bigserial primary key,
  indicator text not null,
  perspective text not null check (perspective in ('A_conta_periodo','B_conteudos_periodo')),
  level int not null check (level between 1 and 4),
  source text not null,
  criteria text,
  unique (indicator, perspective, source)
);

-- A visão passa a expor a qualidade (zero em investigação continua visível como tal)
-- nível da fonte (hierarquia): 1 oficial Meta, 2 agregadores, 3 levantamentos manuais, 4 relatórios consolidados anteriores
create or replace function inst_core.source_level(src text) returns int language sql immutable as $$
  select case when src in ('graph_api','meta_insights_csv','meta_insights') then 1
              when src in ('metricool','supermetrics') then 2
              when src like 'manual%' then 3 else 4 end $$;

-- Última medição válida: maior nível de fonte que tenha valor observado; empate -> observação mais recente -> id mais recente.
-- Fonte oficial sem valor (ausente/erro) NUNCA elimina o valor válido de outra fonte (só linhas 'observed' participam).
drop view if exists inst_core.last_valid_measurement;
create view inst_core.last_valid_measurement as
select distinct on (publication_id, metric) publication_id, metric, value, observed_at, source, quality
from inst_core.measurement where availability = 'observed'
order by publication_id, metric, inst_core.source_level(source), observed_at desc, id desc;

create or replace view inst_core.measurement_under_investigation as
select m.publication_id, m.metric, m.value, m.observed_at, m.source, m.raw_token
from inst_core.measurement m where m.quality = 'zero_under_investigation';

-- Classes de correspondência manual: identidade só é "comprovada" por ID ou link; métricas exatas não provam identidade.
alter table inst_core.manual_match drop constraint if exists manual_match_class_check;
alter table inst_core.manual_match add constraint manual_match_class_check
  check (class in ('identidade_comprovada','metricas_exatas','comprovada','provavel','ambigua','sem_correspondencia','informacao_insuficiente'));
drop index if exists inst_core.manual_match_one_publication;
drop index if exists inst_core.manual_match_one_record;
create unique index if not exists manual_match_one_publication
  on inst_core.manual_match (publication_id) where publication_id is not null and class in ('identidade_comprovada','metricas_exatas','comprovada','provavel');
create unique index if not exists manual_match_one_record
  on inst_core.manual_match (manual_record_id) where class in ('identidade_comprovada','metricas_exatas','comprovada','provavel');
