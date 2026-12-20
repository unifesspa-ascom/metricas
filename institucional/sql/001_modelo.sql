-- Base institucional de métricas (Ascom/Unifesspa) — modelo de dados.
-- Camadas: inst_raw (bruto, PRIVADO e imutável) · inst_core (tratado) · inst_hom (homologado).
-- Este script NÃO é executado em produção sem autorização expressa; veja docs/institucional/IMPLANTACAO.md.
create schema if not exists inst_raw;
create schema if not exists inst_core;
create schema if not exists inst_hom;

-- ---------------------------------------------------------------- BRUTO
create table if not exists inst_raw.import_batch (
  id           bigserial primary key,
  source       text not null check (source in ('meta_insights_csv','historical_workbook','metricool','graph_api','supermetrics','manual_sheet','other')),
  network      text check (network in ('facebook','instagram')),
  kind         text,
  file_name    text,
  file_sha256  char(64) not null,
  byte_size    bigint,
  period_start date,
  period_end   date,
  extracted_at timestamptz,
  imported_at  timestamptz not null default now(),
  status       text not null default 'imported' check (status in ('imported','incomplete','conflict')),
  quality      jsonb not null default '{}'::jsonb,
  notes        text,
  unique (source, network, file_sha256)
);
create table if not exists inst_raw.raw_record (
  batch_id   bigint not null references inst_raw.import_batch(id),
  ordinal    int not null,
  payload    jsonb not null,
  row_sha256 char(64) not null,
  primary key (batch_id, ordinal)
);
-- eventos de lote (duplicidade, sobreposição, supersedido…): o lote em si nunca muda
create table if not exists inst_raw.batch_event (
  id bigserial primary key,
  batch_id bigint references inst_raw.import_batch(id),
  event text not null check (event in ('duplicate_skipped','overlap_detected','incomplete_detected','divergence_detected','note')),
  detail jsonb not null default '{}'::jsonb,
  at timestamptz not null default now()
);

-- --------------------------------------------------------------- TRATADO
create table if not exists inst_core.publication (
  id                      bigserial primary key,
  network                 text not null check (network in ('facebook','instagram')),
  kind                    text not null check (kind in ('feed','reel','story')),
  external_id             text not null,
  shortcode               text,
  permalink               text,
  format                  text,
  published_at_original   timestamp,                 -- como veio da fonte (sem fuso)
  origin_tz               text,                      -- fuso de origem; NULL = não comprovado
  published_at_utc        timestamptz,
  published_at_belem      timestamp,
  published_date_belem    date,
  time_basis              text not null default 'unverified' check (time_basis in ('proven','date_only','unverified')),
  authorship_class        text not null default 'unconfirmed' check (authorship_class in ('own_api','collab_unifesspa','collab_third_party','unconfirmed')),
  collaborator            text,
  first_seen_at           timestamptz not null default now(),
  last_seen_at            timestamptz not null default now(),
  availability_state      text not null default 'unknown' check (availability_state in ('found_in_source','archived','deleted','collab_ended','unavailable_last_query','unknown')),
  availability_changed_at timestamptz,
  availability_reason     text,
  availability_evidence   text,
  comments_state          text not null default 'unknown' check (comments_state in ('enabled','disabled','unavailable','unknown')),
  comments_observed_at    timestamptz,
  origin                  text,
  created_at              timestamptz not null default now(),
  unique (network, kind, external_id)
);
create index if not exists publication_shortcode_idx on inst_core.publication (shortcode);
create index if not exists publication_date_idx on inst_core.publication (published_date_belem);

create table if not exists inst_core.availability_history (
  id bigserial primary key,
  publication_id bigint not null references inst_core.publication(id),
  state text not null, changed_at timestamptz not null default now(),
  reason text, evidence text, source text
);

-- Histórico de medições: somente inclusão. Ausência NÃO é zero.
create table if not exists inst_core.measurement (
  id bigserial primary key,
  publication_id bigint not null references inst_core.publication(id),
  observed_at timestamptz not null,
  source text not null,
  batch_id bigint references inst_raw.import_batch(id),
  metric text not null,
  value numeric,
  availability text not null check (availability in ('observed','unavailable','not_collected')),
  raw_token text,
  unique (publication_id, source, metric, observed_at),
  check ((availability = 'observed') = (value is not null))
);
create index if not exists measurement_pub_idx on inst_core.measurement (publication_id, metric, observed_at);

create table if not exists inst_core.daily_activity (
  id bigserial primary key,
  network text not null check (network in ('facebook','instagram')),
  activity_date date not null,
  metric text not null,
  value numeric,
  availability text not null check (availability in ('observed','unavailable')),
  raw_token text,
  source text not null,
  batch_id bigint references inst_raw.import_batch(id),
  unique (network, activity_date, metric, source, batch_id),
  check ((availability = 'observed') = (value is not null))
);

create table if not exists inst_core.occurrence (
  id bigserial primary key,
  title text not null,
  category text not null,
  start_date date, end_date date,
  dates_status text not null default 'unknown' check (dates_status in ('official','confirmed','pending','unknown')),
  networks text[] not null default '{}',
  indicators text[] not null default '{}',
  description text,
  evidence text,
  recorded_by text,
  confirmation text not null default 'pending' check (confirmation in ('confirmed','documented','pending','hypothesis')),
  visibility text not null check (visibility in ('public','administrative')),
  created_at timestamptz not null default now(),
  check (start_date is null or end_date is null or start_date <= end_date)
);

create table if not exists inst_core.manual_record (
  id bigserial primary key,
  period text not null, sheet text not null, line int not null,
  record_date date, record_date_corrected date,
  reach numeric, likes numeric, comments numeric, shares numeric,
  tokens jsonb not null default '{}'::jsonb,
  batch_id bigint references inst_raw.import_batch(id),
  unique (period, sheet, line)
);
create table if not exists inst_core.manual_match (
  id bigserial primary key,
  manual_record_id bigint not null references inst_core.manual_record(id),
  publication_id bigint references inst_core.publication(id),
  class text not null check (class in ('comprovada','provavel','ambigua','sem_correspondencia','informacao_insuficiente')),
  cost numeric, note text,
  created_at timestamptz not null default now()
);
-- um registro automatizado nunca é associado a mais de uma linha manual como correspondência firme
create unique index if not exists manual_match_one_publication
  on inst_core.manual_match (publication_id) where publication_id is not null and class in ('comprovada','provavel');
create unique index if not exists manual_match_one_record
  on inst_core.manual_match (manual_record_id) where class in ('comprovada','provavel');

create table if not exists inst_core.audit_log (
  id bigserial primary key, at timestamptz not null default now(),
  table_name text not null, op text not null, old_row jsonb, new_row jsonb, note text
);

-- ------------------------------------------------------------ HOMOLOGADO
create table if not exists inst_hom.homologation (
  id bigserial primary key,
  indicator text not null, network text, format text,
  period_type text not null check (period_type in ('month','quarter','year')),
  period_label text not null,
  value numeric,
  coverage text,
  technical_status text not null check (technical_status in ('validated','provisional','manual','unavailable','investigating')),
  institutional_status text not null default 'pending' check (institutional_status in ('homologated','not_homologated','pending')),
  source text, reference_date date, extracted_at timestamptz,
  justification text, approved_by text, approved_at timestamptz,
  version int not null default 1,
  supersedes_id bigint references inst_hom.homologation(id),
  created_at timestamptz not null default now(),
  check (institutional_status <> 'homologated' or (approved_by is not null and approved_at is not null))
);
create table if not exists inst_hom.rectification (
  id bigserial primary key,
  old_id bigint not null references inst_hom.homologation(id),
  new_id bigint not null references inst_hom.homologation(id),
  reason text not null, requested_by text, approved_by text, at timestamptz not null default now()
);
create table if not exists inst_hom.period_closure (
  period_type text not null check (period_type in ('month','quarter','year')),
  period_label text not null,
  closed_at timestamptz not null default now(), closed_by text not null,
  primary key (period_type, period_label)
);
