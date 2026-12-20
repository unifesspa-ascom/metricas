-- 006: metodologia institucional — dicionário de métricas versionado, proteção contra agregações indevidas,
-- indicadores de conta por período, procedência de fontes, duplicidade (feed/reel), vínculos e auditoria manual.
-- Aditivo e idempotente. Nenhum valor histórico é alterado; valores brutos permanecem como recebidos.

-- ------------------------------------------------------------ 1. DICIONÁRIO DE MÉTRICAS (versionado)
create table if not exists inst_core.metric_definition (
  id bigserial primary key,
  metric_key text not null,
  version int not null default 1,
  institutional_name text not null,
  platform_name text,                       -- nome original na plataforma
  store_metric text,                        -- nome usado em measurement/daily_activity (quando houver)
  definition text not null,
  network text not null check (network in ('facebook','instagram','ambas')),
  primary_origin text not null default 'meta',
  channel text,                             -- ferramenta intermediária (graph_api, meta_insights_csv, metricool, supermetrics)
  measured_object text not null check (measured_object in ('conta','publicacao','story','base_seguidores')),
  unit text not null default 'contagem' check (unit in ('contagem','percentual','razao','segundos')),
  granularity text not null check (granularity in ('dia','periodo','acumulado_vida','ponto_no_tempo')),
  window_kind text not null check (window_kind in ('dia','periodo_livre','28_dias','acumulado_vida','ponto_no_tempo','nao_especificada')),
  aggregation_rule text not null check (aggregation_rule in ('aditiva','unica_nao_aditiva','estoque','snapshot_acumulado','taxa','definicao_provisoria')),
  definition_status text not null default 'confirmada' check (definition_status in ('confirmada','provisoria')), -- significado do dado (≠ disponibilidade)
  add_over_time boolean not null,           -- pode somar dias/meses/trimestres?
  add_across_publications boolean not null, -- pode somar publicações?
  add_across_networks boolean not null,     -- pode somar Facebook + Instagram?
  add_across_sources boolean not null default false, -- pode somar o mesmo indicador de ferramentas diferentes? (nunca)
  collected_at date,                        -- data em que a definição foi consultada
  valid_from date not null default date '2020-01-01',
  valid_to date,
  coverage text, limitations text, doc_reference text,
  created_at timestamptz not null default now(),
  unique (metric_key, version),
  check (valid_to is null or valid_to >= valid_from),
  check (add_across_sources = false),
  check (definition_status = 'confirmada' or (aggregation_rule = 'definicao_provisoria' and not add_over_time and not add_across_publications and not add_across_networks))
);
create or replace function inst_core.definition_guard() returns trigger language plpgsql as $$
begin
  if tg_op = 'DELETE' then raise exception 'Definição de métrica não pode ser excluída: crie nova versão'; end if;
  if (to_jsonb(new) - 'valid_to') is distinct from (to_jsonb(old) - 'valid_to') or old.valid_to is not null then
    raise exception 'Definição de métrica é imutável: somente o encerramento da vigência (valid_to) pode ser preenchido; mudanças exigem nova versão';
  end if;
  return new;
end $$;
drop trigger if exists definition_guard on inst_core.metric_definition;
create trigger definition_guard before update or delete on inst_core.metric_definition for each row execute function inst_core.definition_guard();

-- versão em vigor numa data (mudanças futuras de definição não reinterpretam o histórico)
create or replace function inst_core.definition_version_at(k text, d date) returns int language sql stable as $$
  select version from inst_core.metric_definition where metric_key = k and valid_from <= d and (valid_to is null or valid_to >= d)
  order by version desc limit 1 $$;

-- ------------------------------------------------------------ 2. REGRAS DE AGREGAÇÃO
-- definição vigente numa data (o histórico nunca assume automaticamente a versão mais recente)
create or replace function inst_core.definition_at(k text, d date) returns inst_core.metric_definition language sql stable as $$
  select * from inst_core.metric_definition where metric_key = k and valid_from <= d and (valid_to is null or valid_to >= d) order by version desc limit 1 $$;

-- dimensões: tempo, publicacao, rede, fonte, snapshot, taxa
create or replace function inst_core.can_aggregate(k text, dimension text, at_date date default current_date) returns boolean language plpgsql stable as $$
declare d inst_core.metric_definition;
begin
  select * into d from inst_core.definition_at(k, at_date);
  if d.id is null then return false; end if;                       -- métrica sem definição vigente: nada é somado
  if d.definition_status = 'provisoria' then return false; end if; -- significado não comprovado: nada é somado
  return case dimension
    when 'tempo' then d.add_over_time
    when 'publicacao' then d.add_across_publications
    when 'rede' then d.add_across_networks
    when 'fonte' then false
    when 'snapshot' then false
    when 'taxa' then false
    else false end;
end $$;
create or replace function inst_core.assert_aggregable(k text, dimension text, at_date date default current_date) returns void language plpgsql stable as $$
begin
  if not inst_core.can_aggregate(k, dimension, at_date) then
    raise exception 'Agregação não permitida: a métrica "%" não pode ser consolidada por "%" (não aditiva, definição provisória ou sem definição)', k, dimension
      using errcode = 'P0AGG';
  end if;
end $$;

-- ------------------------------------------------------------ 3. PROCEDÊNCIA DAS FONTES
create table if not exists inst_core.source_provenance (
  source text primary key,
  primary_origin text not null,            -- quem produziu o dado (meta, manual, relatorio)
  channel text not null,                   -- como foi obtido
  independence_group text not null         -- fontes do mesmo grupo NÃO são confirmações independentes
);
insert into inst_core.source_provenance(source, primary_origin, channel, independence_group) values
  ('graph_api','meta','graph_api','meta'),
  ('meta_insights_csv','meta','exportacao_meta_insights','meta'),
  ('meta_insights','meta','exportacao_meta_insights','meta'),
  ('metricool','meta','metricool','meta'),
  ('supermetrics','meta','supermetrics','meta')
  on conflict do nothing;
create or replace function inst_core.independence_group(src text) returns text language sql stable as $$
  select coalesce((select independence_group from inst_core.source_provenance where source = src),
                  case when src like 'manual%' then 'manual' else 'outro:' || src end) $$;
create or replace view inst_core.measurement_agreement as
select publication_id, metric,
       count(distinct source) as n_sources,
       count(distinct inst_core.independence_group(source)) as n_independent_groups,
       count(distinct value) = 1 as values_agree,
       (count(distinct inst_core.independence_group(source)) >= 2 and count(distinct value) = 1) as independently_confirmed
from inst_core.measurement where availability = 'observed' group by publication_id, metric;

-- ------------------------------------------------------------ 4. INDICADORES DE CONTA POR PERÍODO
create table if not exists inst_core.period_metric (
  id bigserial primary key,
  network text not null check (network in ('facebook','instagram')),
  metric_key text not null,
  period_start date not null, period_end date not null,
  window_kind text not null,
  value numeric,
  availability text not null check (availability in ('observed','unavailable','not_collected','unsupported')),
  source text not null,
  observed_at timestamptz not null,
  batch_id bigint references inst_raw.import_batch(id),
  definition_version int,
  raw_token text,
  unique (network, metric_key, period_start, period_end, source, observed_at),
  check (period_start <= period_end),
  check ((availability = 'observed') = (value is not null))
);
-- só métricas definidas, e a janela precisa corresponder à definição
create or replace function inst_core.period_metric_guard() returns trigger language plpgsql as $$
declare d inst_core.metric_definition;
begin
  if tg_op <> 'INSERT' then raise exception 'period_metric é somente inclusão'; end if;
  select * into d from inst_core.definition_at(new.metric_key, new.period_end);
  if d.id is null or d.measured_object not in ('conta','base_seguidores') then raise exception 'Métrica de conta "%" não possui definição vigente', new.metric_key; end if;
  if d.definition_status = 'provisoria' then raise exception 'Métrica "%" tem definição provisória: não aceita valor de período', new.metric_key; end if;
  new.definition_version := d.version;
  if d.aggregation_rule = 'estoque' and new.period_start <> new.period_end then
    raise exception 'Estoque "%" refere-se a uma data, não a um período', new.metric_key; end if;
  return new;
end $$;
drop trigger if exists period_metric_guard on inst_core.period_metric;
create trigger period_metric_guard before insert on inst_core.period_metric for each row execute function inst_core.period_metric_guard();
drop trigger if exists period_metric_immutable on inst_core.period_metric;
create trigger period_metric_immutable before update or delete on inst_core.period_metric for each row execute function inst_core.block_mutation();
drop trigger if exists period_metric_no_truncate on inst_core.period_metric;
create trigger period_metric_no_truncate before truncate on inst_core.period_metric for each statement execute function inst_core.block_mutation();

-- carimbo de definição e janela nos registros novos (registros anteriores permanecem como estavam)
alter table inst_core.measurement add column if not exists definition_version int;
alter table inst_core.measurement add column if not exists window_kind text;
alter table inst_core.daily_activity add column if not exists definition_version int;
alter table inst_core.daily_activity add column if not exists window_kind text;
create or replace function inst_core.stamp_definition_measurement() returns trigger language plpgsql as $$
declare d inst_core.metric_definition;
begin
  select * into d from inst_core.metric_definition where store_metric = new.metric and measured_object in ('publicacao','story') and valid_from <= new.observed_at::date
     order by (measured_object = 'publicacao') desc, version desc limit 1;
  if found then new.definition_version := coalesce(new.definition_version, d.version); new.window_kind := coalesce(new.window_kind, d.window_kind);
  else new.window_kind := coalesce(new.window_kind, 'nao_especificada'); end if;
  return new;
end $$;
create or replace function inst_core.stamp_definition_daily() returns trigger language plpgsql as $$
declare d inst_core.metric_definition;
begin
  select * into d from inst_core.metric_definition where store_metric = new.metric and measured_object in ('conta','base_seguidores') and valid_from <= new.activity_date
     order by version desc limit 1;
  if found then new.definition_version := coalesce(new.definition_version, d.version); new.window_kind := coalesce(new.window_kind, 'dia');
  else new.window_kind := coalesce(new.window_kind, 'nao_especificada'); end if;
  return new;
end $$;
drop trigger if exists stamp_definition on inst_core.measurement;
create trigger stamp_definition before insert on inst_core.measurement for each row execute function inst_core.stamp_definition_measurement();
drop trigger if exists stamp_definition on inst_core.daily_activity;
create trigger stamp_definition before insert on inst_core.daily_activity for each row execute function inst_core.stamp_definition_daily();

-- ------------------------------------------------------------ 5. CONSOLIDAÇÃO OFICIAL (único caminho de agregação)
-- Situação do inventário (completude do conjunto de publicações) — distinta da cobertura da métrica
create table if not exists inst_core.inventory_status (
  id bigserial primary key,
  network text not null check (network in ('facebook','instagram')),
  kind_family text not null check (kind_family in ('feed_reel','story')),
  period_start date not null, period_end date not null,
  status text not null check (status in ('completo','parcial','desconhecido')),
  basis text not null,
  recorded_at timestamptz not null default now(),
  check (period_start <= period_end)
);
drop trigger if exists inventory_status_protect on inst_core.inventory_status;
create trigger inventory_status_protect before update or delete on inst_core.inventory_status for each row execute function inst_core.block_mutation();

-- Conta: valor oficial da janela exata; ou soma diária só se aditiva no tempo, com cobertura completa e uma única versão de definição;
-- caso contrário n/d com o motivo (nunca zero, nunca soma de alcance).
drop function if exists inst_core.consolidate_account(text, text, date, date);
create function inst_core.consolidate_account(p_network text, p_metric text, d1 date, d2 date)
returns table(value numeric, status text, reason text, method text, definition_versions int[], ressalva text) language plpgsql stable as $$
declare a inst_core.metric_definition; b inst_core.metric_definition; v numeric; n int; need int; src text; vers int[]; unproven int;
begin
  select * into a from inst_core.definition_at(p_metric, d1);
  select * into b from inst_core.definition_at(p_metric, d2);
  if a.id is null or b.id is null or a.measured_object not in ('conta','base_seguidores') then
    return query select null::numeric, 'nd', 'Métrica sem definição institucional vigente no período'::text, 'nenhum'::text, null::int[], null::text; return; end if;
  if a.version <> b.version then
    return query select null::numeric, 'definicao_mista', format('A definição de "%s" mudou dentro do período (v%s → v%s): consolide cada versão separadamente', p_metric, a.version, b.version)::text,
      'nenhum'::text, array[a.version, b.version], null::text; return; end if;
  if b.definition_status = 'provisoria' then
    return query select null::numeric, 'definicao_provisoria', format('"%s" tem definição provisória (significado não comprovado): não é somada nem homologável', p_metric)::text,
      'nenhum'::text, array[b.version], null::text; return; end if;
  select pm.value, pm.source into v, src from inst_core.period_metric pm
   where pm.network = p_network and pm.metric_key = p_metric and pm.period_start = d1 and pm.period_end = d2 and pm.availability = 'observed'
   order by inst_core.source_level(pm.source), pm.observed_at desc, pm.id desc limit 1;
  if found then return query select v, 'ok', null::text, ('valor oficial da janela (' || src || ')')::text, array[b.version], null::text; return; end if;
  if b.add_over_time and b.store_metric is not null then
    need := (d2 - d1) + 1;
    select count(*), sum(dc.value) into n, v from inst_core.daily_activity_current dc
     where dc.network = p_network and dc.metric = b.store_metric and dc.activity_date between d1 and d2 and dc.value is not null;
    select array_agg(distinct x.definition_version) filter (where x.definition_version is not null), count(*) filter (where x.definition_version is null)
      into vers, unproven from inst_core.daily_activity x
     where x.network = p_network and x.metric = b.store_metric and x.activity_date between d1 and d2 and x.availability = 'observed';
    if coalesce(array_length(vers, 1), 0) > 1 or (vers is not null and vers[1] <> b.version) then
      return query select null::numeric, 'definicao_mista', 'Os valores diários foram coletados sob versões de definição diferentes da vigente'::text, 'nenhum'::text, vers, null::text; return; end if;
    if n = need then
      return query select v, 'ok', null::text, 'soma de valores diários (métrica aditiva)'::text, array[b.version],
        case when unproven > 0 then format('%s valores diários sem definição original comprovada (carga anterior ao dicionário)', unproven) end; return; end if;
    return query select null::numeric, 'incompleto', format('Cobertura diária incompleta (%s de %s dias): n/d, ausência não é zero', n, need)::text, 'nenhum'::text, array[b.version], null::text; return;
  end if;
  return query select null::numeric, 'nd',
    format('Métrica não aditiva no tempo (%s): não há valor oficial para a janela %s a %s e a soma de períodos menores é proibida', b.aggregation_rule, d1, d2)::text,
    'nenhum'::text, array[b.version], null::text;
end $$;

-- Publicações: soma só se aditiva entre publicações; devolve cobertura da métrica e situação do inventário (conceitos distintos)
drop function if exists inst_core.consolidate_publications(text, text, date, date);
create function inst_core.consolidate_publications(p_network text, p_metric text, d1 date, d2 date)
returns table(value numeric, status text, reason text, eligible bigint, with_measure bigint, without_measure bigint, coverage_pct numeric,
              inventory_status text, ressalva text) language plpgsql stable as $$
declare d inst_core.metric_definition; v numeric; el bigint; wm bigint; fam text[]; inv text; vers int[]; unproven bigint; why text; fam_name text;
begin
  select * into d from inst_core.definition_at(p_metric, d2);
  if d.id is null or d.measured_object not in ('publicacao','story') then
    return query select null::numeric, 'nd', 'Métrica sem definição institucional vigente'::text, 0::bigint, 0::bigint, 0::bigint, null::numeric, 'desconhecido'::text, null::text; return; end if;
  fam := case when d.measured_object = 'story' then array['story'] else array['feed','reel'] end;
  fam_name := case when d.measured_object = 'story' then 'story' else 'feed_reel' end;
  select s.status into inv from inst_core.inventory_status s where s.network = p_network and s.kind_family = fam_name and s.period_start <= d1 and s.period_end >= d2
   order by s.id desc limit 1;
  inv := coalesce(inv, 'desconhecido');
  select count(*) into el from inst_core.publication p where p.network = p_network and p.kind = any(fam) and p.inclusion_status = 'included' and p.published_date_belem between d1 and d2;
  if not d.add_across_publications or d.definition_status = 'provisoria' then
    return query select null::numeric, 'nd', format('Métrica "%s" não aditiva entre publicações: a soma não representa público único', p_metric)::text, el, 0::bigint, el, null::numeric, inv, null::text; return; end if;
  select sum(l.value), count(*) into v, wm from inst_core.publication p join inst_core.last_valid_measurement l on l.publication_id = p.id and l.metric = d.store_metric
   where p.network = p_network and p.kind = any(fam) and p.inclusion_status = 'included' and p.published_date_belem between d1 and d2;
  -- versões de definição das medições consideradas (legado sem carimbo mantém a ressalva)
  select array_agg(distinct m.definition_version) filter (where m.definition_version is not null), count(*) filter (where m.definition_version is null)
    into vers, unproven from inst_core.measurement m join inst_core.publication p on p.id = m.publication_id
   where p.network = p_network and p.kind = any(fam) and p.inclusion_status = 'included' and p.published_date_belem between d1 and d2 and m.metric = d.store_metric and m.availability = 'observed';
  if el = 0 then
    return query select null::numeric, 'inventario_vazio', 'Nenhuma publicação elegível no período (inventário vazio: não é zero)'::text, 0::bigint, 0::bigint, 0::bigint, null::numeric, inv, null::text; return; end if;
  if coalesce(array_length(vers, 1), 0) > 1 then
    return query select null::numeric, 'definicao_mista', 'Medições coletadas sob versões de definição diferentes: consolide cada versão separadamente'::text, el, wm, el - wm, null::numeric, inv, null::text; return; end if;
  if wm = 0 then
    select string_agg(x.av || ': ' || x.n, ', ') into why from (
      select m.availability av, count(distinct m.publication_id) n from inst_core.measurement m join inst_core.publication p on p.id = m.publication_id
       where p.network = p_network and p.kind = any(fam) and p.inclusion_status = 'included' and p.published_date_belem between d1 and d2 and m.metric = d.store_metric and m.availability <> 'observed' group by 1) x;
    return query select null::numeric, 'indisponivel', coalesce('Sem medição válida (' || why || ')', 'Sem medição coletada para a métrica')::text, el, 0::bigint, el, 0::numeric, inv, null::text; return; end if;
  return query select v, case when wm = el then 'completo' else 'parcial' end,
    case when wm < el then format('Resultado parcial: %s de %s publicações com medição; as demais não foram extrapoladas nem tratadas como zero', wm, el) end,
    el, wm, el - wm, round(100.0 * wm / el, 1), inv,
    case when unproven > 0 then format('%s medições sem definição original comprovada (carga anterior ao dicionário)', unproven) end;
end $$;

drop function if exists inst_core.consolidate_networks(text, date, date);
create function inst_core.consolidate_networks(p_metric text, d1 date, d2 date)
returns table(value numeric, status text, reason text) language plpgsql stable as $$
declare a numeric; b numeric; sa text; sb text;
begin
  if not inst_core.can_aggregate(p_metric, 'rede', d2) then
    return query select null::numeric, 'nd', format('Métrica "%s" não pode ser somada entre Facebook e Instagram (não representa público institucional único)', p_metric)::text; return; end if;
  select c.value, c.status into a, sa from inst_core.consolidate_account('facebook', p_metric, d1, d2) c;
  select c.value, c.status into b, sb from inst_core.consolidate_account('instagram', p_metric, d1, d2) c;
  if sa <> 'ok' or sb <> 'ok' then return query select null::numeric, 'incompleto', 'Uma das redes não tem valor completo'::text; return; end if;
  return query select a + b, 'ok', null::text;
end $$;

-- ------------------------------------------------------------ 5b. HOMOLOGAÇÃO: metodologia obrigatória
alter table inst_hom.homologation add column if not exists metric_key text;
alter table inst_hom.homologation add column if not exists aggregation_method text;
alter table inst_hom.homologation add column if not exists method_evidence text;
alter table inst_hom.homologation add column if not exists institutional_treatment text;
alter table inst_hom.homologation add column if not exists unique_criterion text;
alter table inst_hom.homologation add column if not exists coverage_status text;
alter table inst_hom.homologation add column if not exists coverage_pct numeric;
-- registros anteriores à 006 ficam como 'legado' (preservados, nunca homologados por esta migração); novos entram como 'pendente'
alter table inst_hom.homologation add column if not exists methodology_status text not null default 'legado';
alter table inst_hom.homologation alter column methodology_status set default 'pendente';
alter table inst_hom.homologation drop constraint if exists homologation_methodology_status_check;
alter table inst_hom.homologation add constraint homologation_methodology_status_check check (methodology_status in ('legado','pendente','validada'));
alter table inst_hom.homologation drop constraint if exists homologation_coverage_status_check;
alter table inst_hom.homologation add constraint homologation_coverage_status_check check (coverage_status is null or coverage_status in ('completo','parcial','indisponivel'));

create or replace function inst_hom.period_range(ptype text, label text) returns daterange language plpgsql immutable as $$
declare y int; q int; m int;
begin
  if ptype = 'year' and label ~ '^\d{4}$' then y := label::int; return daterange(make_date(y,1,1), make_date(y,12,31), '[]'); end if;
  if ptype = 'quarter' then
    if label ~ '^[TQ][1-4]/\d{4}$' then q := substr(label,2,1)::int; y := substr(label,4)::int;
    elsif label ~ '^\d{4}-[TQ][1-4]$' then y := substr(label,1,4)::int; q := substr(label,7,1)::int;
    else raise exception 'Rótulo de trimestre inválido: %', label; end if;
    return daterange(make_date(y,(q-1)*3+1,1), (make_date(y,(q-1)*3+1,1) + interval '3 months' - interval '1 day')::date, '[]');
  end if;
  if ptype = 'month' and label ~ '^\d{4}-(0[1-9]|1[0-2])$' then
    y := substr(label,1,4)::int; m := substr(label,6,2)::int;
    return daterange(make_date(y,m,1), (make_date(y,m,1) + interval '1 month' - interval '1 day')::date, '[]');
  end if;
  raise exception 'Período inválido (% / %)', ptype, label;
end $$;

create or replace function inst_hom.validate_methodology(h inst_hom.homologation) returns void language plpgsql stable as $$
declare dim text; rng daterange; d inst_core.metric_definition; pm_ok boolean; at_d date; sums text[] := array['soma_no_tempo','soma_entre_publicacoes','soma_entre_redes','soma_entre_fontes','soma_de_snapshots','media_de_taxas'];
begin
  if h.aggregation_method is null then raise exception 'Homologação exige método de agregação declarado (sem método não há homologação)'; end if;
  if h.aggregation_method <> all (array['soma_no_tempo','soma_entre_publicacoes','soma_entre_redes','soma_entre_fontes','soma_de_snapshots','media_de_taxas','valor_oficial_da_janela','contagem','manual']) then
    raise exception 'Método de agregação desconhecido: %', h.aggregation_method; end if;
  begin rng := inst_hom.period_range(h.period_type, h.period_label); exception when others then rng := null; end;
  at_d := coalesce(upper(rng) - 1, current_date);
  if h.metric_key is not null then
    select * into d from inst_core.definition_at(h.metric_key, at_d);
    if d.id is null then raise exception 'Métrica "%" sem definição vigente no período', h.metric_key; end if;
    if d.definition_status = 'provisoria' then raise exception 'Métrica "%" tem definição provisória: não pode ser homologada', h.metric_key; end if;
  end if;
  if h.aggregation_method = any(sums) then
    if h.metric_key is null then raise exception 'Método de soma exige a métrica de origem (metric_key)'; end if;
    dim := case h.aggregation_method when 'soma_no_tempo' then 'tempo' when 'soma_entre_publicacoes' then 'publicacao' when 'soma_entre_redes' then 'rede'
           when 'soma_entre_fontes' then 'fonte' when 'soma_de_snapshots' then 'snapshot' else 'taxa' end;
    perform inst_core.assert_aggregable(h.metric_key, dim, at_d);
  elsif h.aggregation_method = 'valor_oficial_da_janela' then
    if h.metric_key is null or h.network is null or h.source is null or rng is null then
      raise exception 'Valor oficial da janela exige métrica, rede, fonte e período válido'; end if;
    select exists (select 1 from inst_core.period_metric pm where pm.network = h.network and pm.metric_key = h.metric_key and pm.period_start = lower(rng) and pm.period_end = upper(rng) - 1
                    and pm.source = h.source and pm.availability = 'observed' and pm.value = h.value) into pm_ok;
    if not pm_ok then raise exception 'Valor oficial da janela sem procedência compatível: não há valor observado de "%" em % com fonte "%" para o período %', h.metric_key, h.network, h.source, h.period_label; end if;
  elsif h.aggregation_method = 'contagem' then
    if coalesce(length(trim(h.unique_criterion)), 0) < 10 then raise exception 'Contagem exige critério de unicidade definido (unique_criterion)'; end if;
  elsif h.aggregation_method = 'manual' then
    if coalesce(length(trim(h.method_evidence)), 0) < 10 then raise exception 'Método manual exige evidência registrada (method_evidence)'; end if;
    if h.metric_key is not null and d.aggregation_rule <> 'aditiva' and coalesce(length(trim(h.institutional_treatment)), 0) < 10 then
      raise exception 'Agregação manual de métrica não aditiva exige tratamento institucional específico (institutional_treatment)'; end if;
  end if;
  -- cobertura: resultado parcial nunca é apresentado como total completo
  if h.aggregation_method in ('soma_no_tempo','soma_entre_publicacoes','soma_entre_redes','contagem') then
    if h.coverage_status is null then raise exception 'Homologação baseada em soma/contagem exige situação da cobertura (coverage_status)'; end if;
    if h.coverage_status <> 'completo' and (h.technical_status = 'validated' or coalesce(length(trim(h.coverage)), 0) = 0) then
      raise exception 'Resultado % não pode ser validado como total: descreva a cobertura e use situação técnica provisória', h.coverage_status; end if;
  end if;
  if h.coverage_pct is not null and (h.coverage_pct < 0 or h.coverage_pct > 100) then raise exception 'Cobertura percentual inválida'; end if;
end $$;

create or replace function inst_hom.aggregation_guard() returns trigger language plpgsql as $$
begin
  if tg_op = 'INSERT' then
    -- homologado na criação (inclusive retificação): metodologia completa e obrigatória
    if new.institutional_status = 'homologated' or new.aggregation_method is not null then
      perform inst_hom.validate_methodology(new);
      new.methodology_status := 'validada';
    else
      new.methodology_status := 'pendente';  -- proposta sem método: não pode ser homologada
    end if;
    return new;
  end if;
  -- transição para homologado: revalida contra as definições vigentes; legado e pendente sem método não passam
  if new.institutional_status = 'homologated' and old.institutional_status <> 'homologated' then
    perform inst_hom.validate_methodology(new);
    new.methodology_status := 'validada';
  end if;
  return new;
end $$;
drop trigger if exists aggregation_guard on inst_hom.homologation;
create trigger aggregation_guard before insert or update on inst_hom.homologation for each row execute function inst_hom.aggregation_guard();

-- retificação preserva (e revalida) a metodologia; permite informar novos parâmetros
drop function if exists inst_hom.rectify(bigint, numeric, text, text, text, text);
create or replace function inst_hom.rectify(old_id bigint, new_value numeric, reason text, requested_by text, approved_by text, new_status text default 'homologated',
    p_metric_key text default null, p_method text default null, p_method_evidence text default null, p_treatment text default null, p_unique text default null,
    p_coverage_status text default null, p_coverage_pct numeric default null)
returns bigint language plpgsql as $$
declare o inst_hom.homologation; nid bigint;
begin
  select * into o from inst_hom.homologation where id = old_id;
  if not found then raise exception 'Homologação % inexistente', old_id; end if;
  if reason is null or reason = '' then raise exception 'Retificação exige justificativa'; end if;
  if approved_by is null then raise exception 'Retificação exige aprovador'; end if;
  insert into inst_hom.homologation(indicator, network, format, period_type, period_label, value, coverage, technical_status, institutional_status,
      source, reference_date, extracted_at, justification, approved_by, approved_at, version, supersedes_id,
      metric_key, aggregation_method, method_evidence, institutional_treatment, unique_criterion, coverage_status, coverage_pct)
  values (o.indicator, o.network, o.format, o.period_type, o.period_label, new_value, o.coverage, o.technical_status, new_status,
      o.source, o.reference_date, now(), reason, approved_by, now(), o.version + 1, o.id,
      coalesce(p_metric_key, o.metric_key), coalesce(p_method, o.aggregation_method), coalesce(p_method_evidence, o.method_evidence), coalesce(p_treatment, o.institutional_treatment),
      coalesce(p_unique, o.unique_criterion), coalesce(p_coverage_status, o.coverage_status), coalesce(p_coverage_pct, o.coverage_pct))
  returning id into nid;
  insert into inst_hom.rectification(old_id, new_id, reason, requested_by, approved_by) values (o.id, nid, reason, requested_by, approved_by);
  return nid;
end $$;

-- decisão de publicação: a homologação precisa ter metodologia válida hoje (legado preservado, sem nova metodologia)
create or replace function inst_hom.check_decision() returns trigger language plpgsql as $$
declare h inst_hom.homologation;
begin
  select * into h from inst_hom.homologation where id = new.homologation_id and institutional_status = 'homologated';
  if not found then raise exception 'Só indicador homologado pode ter publicação decidida'; end if;
  if h.methodology_status = 'pendente' then raise exception 'Homologação sem metodologia validada não pode ser publicada'; end if;
  if h.methodology_status = 'validada' then perform inst_hom.validate_methodology(h); end if;
  return new;
end $$;

-- ------------------------------------------------------------ 6. DUPLICIDADE, VÍNCULOS, COMPONENTES
alter table inst_core.publication drop constraint if exists publication_inclusion_status_check;
alter table inst_core.publication add constraint publication_inclusion_status_check check (inclusion_status in ('included','under_review','excluded','duplicate'));
alter table inst_core.publication add column if not exists duplicate_of bigint references inst_core.publication(id);
alter table inst_core.publication add column if not exists duplicate_evidence text;
alter table inst_core.publication drop constraint if exists publication_duplicate_chk;
alter table inst_core.publication add constraint publication_duplicate_chk
  check ((inclusion_status = 'duplicate') = (duplicate_of is not null) and (duplicate_of is null or duplicate_of <> id));

create table if not exists inst_core.duplicate_finding (
  id bigserial primary key,
  publication_a bigint not null references inst_core.publication(id),
  publication_b bigint not null references inst_core.publication(id),
  class text not null check (class in ('comprovada','possivel')),
  evidence text not null,
  status text not null default 'aberta' check (status in ('aberta','confirmada','descartada')),
  created_at timestamptz not null default now(),
  check (publication_a < publication_b),
  unique (publication_a, publication_b, class)
);
-- decisão sobre duplicidade (nada é excluído: a publicação duplicada permanece, marcada e fora da contagem)
create or replace function inst_core.mark_duplicate(dup bigint, canon bigint, evidence text) returns void language plpgsql as $$
declare a inst_core.publication; b inst_core.publication;
begin
  if evidence is null or evidence = '' then raise exception 'Duplicidade exige evidência'; end if;
  select * into a from inst_core.publication where id = dup; select * into b from inst_core.publication where id = canon;
  if a.network <> b.network then raise exception 'Duplicidade só entre publicações da mesma rede'; end if;
  if (a.kind = 'story') <> (b.kind = 'story') then raise exception 'Story nunca é duplicata de feed/reel'; end if;
  if not exists (select 1 from inst_core.duplicate_finding f where f.class = 'comprovada' and f.publication_a = least(dup, canon) and f.publication_b = greatest(dup, canon)) then
    raise exception 'Só duplicidade comprovada (identificador, shortcode ou link em comum) pode ser marcada';
  end if;
  update inst_core.publication set inclusion_status = 'duplicate', duplicate_of = canon, duplicate_evidence = evidence where id = dup;
  update inst_core.duplicate_finding set status = 'confirmada' where publication_a = least(dup, canon) and publication_b = greatest(dup, canon) and class = 'comprovada';
end $$;

-- vínculo entre redes (mesmo conteúdo compartilhado): continua sendo uma publicação em cada rede
create table if not exists inst_core.publication_link (
  id bigserial primary key,
  publication_a bigint not null references inst_core.publication(id),
  publication_b bigint not null references inst_core.publication(id),
  relation text not null check (relation in ('compartilhada_entre_redes')),
  evidence text not null,
  created_at timestamptz not null default now(),
  check (publication_a < publication_b),
  unique (publication_a, publication_b, relation)
);
create or replace function inst_core.publication_link_guard() returns trigger language plpgsql as $$
begin
  if (select network from inst_core.publication where id = new.publication_a) = (select network from inst_core.publication where id = new.publication_b) then
    raise exception 'Vínculo entre redes exige publicações de redes diferentes (mesma rede: use duplicidade comprovada)'; end if;
  return new;
end $$;
drop trigger if exists publication_link_guard on inst_core.publication_link;
create trigger publication_link_guard before insert on inst_core.publication_link for each row execute function inst_core.publication_link_guard();

-- componentes de carrossel: uma publicação, vários componentes preservados
create table if not exists inst_core.publication_component (
  id bigserial primary key,
  publication_id bigint not null references inst_core.publication(id),
  ordinal int not null,
  component_id text not null,
  media_type text,
  source text,
  unique (publication_id, ordinal),
  unique (component_id)
);

-- ------------------------------------------------------------ 7. AUDITORIA MANUAL FUTURA
create table if not exists inst_core.manual_audit_finding (
  id bigserial primary key,
  manual_record_id bigint references inst_core.manual_record(id),
  publication_id bigint references inst_core.publication(id),
  finding text not null check (finding in ('duplicidade_manual','publicacao_omitida','formula_incorreta','alcance_somado','divergencia_oficial','colaboracao','arquivada_desarquivada')),
  detail text not null,
  status text not null default 'aberta' check (status in ('aberta','confirmada','descartada')),
  created_at timestamptz not null default now()
);
-- achados nunca alteram publicações, medições ou homologações automaticamente

-- ------------------------------------------------------------ 8. DISPONIBILIDADE DOS INDICADORES DE CONTA (matriz)
create table if not exists inst_core.metric_availability (
  id bigserial primary key,
  metric_key text not null, network text not null, channel text not null,
  granularity text not null, window_description text,
  availability text not null check (availability in ('confirmada_nos_dados','confirmada_na_ferramenta','documentada_nao_testada','nao_disponivel','nao_verificada')),
  evidence text not null, verified_at date not null,
  unique (metric_key, network, channel)
);

-- ------------------------------------------------------------ 9. DICIONÁRIO INICIAL (consultado em 19/12/2026)
-- (chave, nome institucional, nome na plataforma, métrica armazenada, definição, rede, objeto, granularidade, janela, regra, tempo, publicações, redes, cobertura, limitações)
insert into inst_core.metric_definition(metric_key, institutional_name, platform_name, store_metric, definition, network, measured_object, granularity, window_kind, aggregation_rule,
  add_over_time, add_across_publications, add_across_networks, collected_at, coverage, limitations, doc_reference, channel)
select * from (values
 ('reach','Alcance da publicação','reach','reach','Contas únicas que viram a publicação (acumulado desde a publicação).','ambas','publicacao','acumulado_vida','acumulado_vida','unica_nao_aditiva',false,false,false,date '2026-12-19','Todas as publicações com medição','A soma entre publicações NÃO é público único (a mesma pessoa pode ver várias).','https://developers.facebook.com/docs/instagram-platform/reference/ig-media/insights','graph_api'),
 ('views','Visualizações da publicação','views','views','Exibições totais, inclusive repetidas (acumulado).','ambas','publicacao','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Conforme disponibilidade','Snapshots acumulados da mesma publicação não se somam entre si.','https://developers.facebook.com/docs/instagram-platform/reference/ig-media/insights','graph_api'),
 ('impressions','Impressões da publicação','impressions','impressions','Exibições totais (métrica descontinuada em parte das fontes).','ambas','publicacao','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Conforme disponibilidade','Pode ter sido substituída por visualizações; não equivale a alcance.',null,'graph_api'),
 ('viewers','Visualizadores da publicação','viewers','viewers','Contas únicas que viram a publicação.','ambas','publicacao','acumulado_vida','acumulado_vida','unica_nao_aditiva',false,false,false,date '2026-12-19','Conforme disponibilidade','Não aditiva.',null,'graph_api'),
 ('likes','Curtidas','likes','likes','Curtidas recebidas (acumulado).','ambas','publicacao','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Conforme disponibilidade','Facebook: reações nativas não homologadas.',null,'graph_api'),
 ('comments','Comentários','comments','comments','Comentários recebidos (acumulado).','ambas','publicacao','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Conforme disponibilidade','Comentários bloqueados ou apagados alteram a contagem.',null,'graph_api'),
 ('shares','Compartilhamentos','shares','shares','Compartilhamentos (acumulado).','ambas','publicacao','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Conforme disponibilidade',null,null,'graph_api'),
 ('saves','Salvamentos','saved','saves','Salvamentos (acumulado).','instagram','publicacao','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Conforme disponibilidade',null,null,'graph_api'),
 ('reactions_export','Reações (exportação)','reactions','reactions_export','Soma de reações nativas informada em exportação.','facebook','publicacao','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Não homologada','Definição institucional pendente.',null,'meta_insights_csv'),
 ('follows','Seguidores atribuídos à publicação','follows','follows','Contas que passaram a seguir após a publicação.','instagram','publicacao','acumulado_vida','acumulado_vida','unica_nao_aditiva',false,false,false,date '2026-12-19','Conforme disponibilidade','Atribuição pode se sobrepor entre publicações.',null,'graph_api'),
 ('clicks','Cliques da publicação','clicks','clicks','Cliques (acumulado).','ambas','publicacao','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Conforme disponibilidade',null,null,'graph_api'),
 ('replies','Respostas (stories)','replies','replies','Respostas a stories.','instagram','story','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Conforme disponibilidade',null,null,'graph_api'),
 ('navigation','Navegação (stories)','navigation','navigation','Ações de navegação em stories.','instagram','story','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Conforme disponibilidade',null,null,'graph_api'),
 ('profile_visits','Visitas ao perfil atribuídas à publicação','profile_visits','profile_visits','Visitas ao perfil a partir da publicação.','instagram','publicacao','acumulado_vida','acumulado_vida','aditiva',false,true,true,date '2026-12-19','Conforme disponibilidade',null,null,'graph_api'),
 ('account_reach_unique','Alcance único da conta','Alcance / Contas alcançadas','reach','Contas únicas alcançadas pela conta, em todos os formatos, na janela informada.','ambas','conta','periodo','periodo_livre','unica_nao_aditiva',false,false,false,date '2026-12-19','Valor diário na exportação; valor de período só quando a fonte entrega a janela exata','Nunca somar dias, meses, trimestres, publicações ou redes.','https://developers.facebook.com/docs/instagram-platform/reference/ig-user/insights','meta_insights_csv'),
 ('accounts_engaged','Contas engajadas','accounts_engaged','accounts_engaged','Contas únicas que interagiram com o conteúdo na janela.','instagram','conta','periodo','periodo_livre','unica_nao_aditiva',false,false,false,date '2026-12-19','Não presente na exportação diária','Não aditiva.','https://developers.facebook.com/docs/instagram-platform/reference/ig-user/insights','graph_api'),
 ('views_account','Visualizações da conta','Visualizações','views','Exibições totais de conteúdo e perfil, inclusive repetidas.','ambas','conta','dia','dia','aditiva',true,false,true,date '2026-12-19','Exportação diária','Não é público único.',null,'meta_insights_csv'),
 ('viewers_account','Visualizadores da conta','Visualizadores','viewers','Contas únicas que viram o conteúdo (Facebook).','facebook','conta','dia','dia','unica_nao_aditiva',false,false,false,date '2026-12-19','Exportação diária','Não aditiva.',null,'meta_insights_csv'),
 ('interactions_account','Interações da conta (plataforma)','Interações com o conteúdo','interactions_platform','Interações totais informadas pela plataforma.','ambas','conta','dia','dia','aditiva',true,false,true,date '2026-12-19','Exportação diária','Diferente da interação calculada pela soma de curtidas, comentários, compartilhamentos e salvos.',null,'meta_insights_csv'),
 ('profile_visits_account','Visitas ao perfil','Visitas','profile_visits','Visitas ao perfil/página (contagem, inclui repetidas).','ambas','conta','dia','dia','aditiva',true,false,true,date '2026-12-19','Exportação diária',null,null,'meta_insights_csv'),
 ('link_clicks_account','Cliques em links','Cliques no link','link_clicks','Cliques em links do perfil/página.','ambas','conta','dia','dia','aditiva',true,false,true,date '2026-12-19','Exportação diária',null,null,'meta_insights_csv'),
 ('followers_gained','Seguidores conquistados','follower_count / followersGained','followers_gained','Novos seguidores no dia, sem descontar perdas.','ambas','base_seguidores','dia','dia','aditiva',true,false,false,date '2026-12-19','Sem dado diário na exportação','Saldo líquido nunca é seguidores conquistados. Seguidores de redes diferentes se sobrepõem.',null,'supermetrics'),
 ('followers_lost','Seguidores perdidos','followersLost','followers_lost','Seguidores perdidos no dia.','ambas','base_seguidores','dia','dia','aditiva',true,false,false,date '2026-12-19','Sem dado diário na exportação',null,null,'metricool'),
 ('followers_net','Saldo de seguidores','follows (saldo)',null,'Seguidores conquistados menos perdidos no dia (calculado a partir de conquistados e perdidos da mesma fonte).','ambas','base_seguidores','dia','dia','aditiva',true,false,false,date '2026-12-19','Sem dado diário na exportação','Saldo líquido nunca é seguidores conquistados. Exige conquistados e perdidos da mesma fonte e dia.',null,'metricool'),
 ('followers_stock','Estoque de seguidores','followers / fbFollowers','followers_stock','Total de seguidores numa data de referência.','ambas','base_seguidores','ponto_no_tempo','ponto_no_tempo','estoque',false,false,false,date '2026-12-19','Não coletado na exportação','Estoques de datas diferentes nunca se somam; de redes diferentes não representam público único.',null,'metricool'),
 ('engagement_rate','Taxa de engajamento','engagement','engagement_rate','Interações por alcance (razão calculada pela ferramenta).','ambas','conta','periodo','periodo_livre','taxa',false,false,false,date '2026-12-19','Não coletada','Taxas não se somam nem se tira média de médias; recalcular a partir do numerador e do denominador.',null,'metricool')
) v(metric_key, institutional_name, platform_name, store_metric, definition, network, measured_object, granularity, window_kind, aggregation_rule,
    add_over_time, add_across_publications, add_across_networks, collected_at, coverage, limitations, doc_reference, channel)
on conflict (metric_key, version) do nothing;

-- Coluna "Seguidores" da exportação diária do Meta Insights: DISPONIBILIDADE confirmada, SIGNIFICADO provisório.
-- Armazenada como indicador próprio, nunca convertida em saldo ou conquistados; sem soma e sem homologação.
insert into inst_core.metric_definition(metric_key, institutional_name, platform_name, store_metric, definition, network, measured_object, granularity, window_kind, aggregation_rule,
  definition_status, add_over_time, add_across_publications, add_across_networks, collected_at, coverage, limitations, channel)
values ('followers_flow_provisional','Seguidores (exportação do Insights) — definição provisória','Seguidores','followers_flow',
  'Valor diário da coluna "Seguidores" da exportação do Meta Insights, preservado como recebido. O significado (conquistados × saldo) não é oficialmente documentado.',
  'ambas','base_seguidores','dia','dia','definicao_provisoria','provisoria',false,false,false,date '2026-12-19','Exportação diária 2025–2026',
  'Comparação empírica indica coincidência com seguidores conquistados, mas não há documentação oficial e o Instagram de 2025 não pôde ser comparado. Não converter em saldo nem em conquistados sem decisão institucional.',
  'meta_insights_csv')
on conflict (metric_key, version) do nothing;

-- Evidências sobre o significado de uma definição (separadas da disponibilidade do dado)
create table if not exists inst_core.definition_evidence (
  id bigserial primary key,
  metric_key text not null, network text not null, period_description text not null,
  compared_with text not null, comparable_days int not null, matches_gained int not null, matches_net int not null,
  divergences int not null, summary text not null, verified_at date not null,
  unique (metric_key, network, period_description, compared_with)
);
drop trigger if exists definition_evidence_protect on inst_core.definition_evidence;
create trigger definition_evidence_protect before update or delete on inst_core.definition_evidence for each row execute function inst_core.block_mutation();
alter table inst_core.metric_availability add column if not exists meaning_status text not null default 'nao_aplicavel';
alter table inst_core.metric_availability drop constraint if exists metric_availability_meaning_status_check;
alter table inst_core.metric_availability add constraint metric_availability_meaning_status_check check (meaning_status in ('confirmado','provisorio','nao_aplicavel'));

-- Matriz de disponibilidade (verificada em 19/12/2026: dados reais importados; catálogos de métricas do Metricool e do Supermetrics; documentação da Graph API)
insert into inst_core.metric_availability(metric_key, network, channel, granularity, window_description, availability, evidence, verified_at)
select m, n, c, g, w, a, e, date '2026-12-19' from (values
 ('account_reach_unique','instagram','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Alcance da exportação diária'),
 ('account_reach_unique','instagram','graph_api','periodo','janela livre','documentada_nao_testada','insights da conta com total_value e janela since/until; sem teste com credencial nesta rodada'),
 ('account_reach_unique','instagram','supermetrics','dia/periodo','pré-agregado','confirmada_na_ferramenta','IGI: reach, marcado como não agregável; para janela maior pedir a agregação direta, nunca somar linhas'),
 ('account_reach_unique','instagram','metricool','dia','série diária','confirmada_na_ferramenta','IGEV06 Account Reach timeline (agregação SUM da ferramenta: não representa único no período)'),
 ('account_reach_unique','facebook','meta_insights_csv','dia','um dia','nao_disponivel','a exportação do Facebook traz Visualizadores, não Alcance'),
 ('account_reach_unique','facebook','metricool','dia','-','nao_disponivel','FBEV11 é média de alcance por publicação; impressões da página descontinuadas'),
 ('account_reach_unique','facebook','supermetrics','-','-','nao_verificada','fonte do Facebook não consultada nesta rodada'),
 ('viewers_account','facebook','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Visualizadores'),
 ('accounts_engaged','instagram','meta_insights_csv','-','-','nao_disponivel','coluna ausente na exportação'),
 ('accounts_engaged','instagram','supermetrics','periodo','pré-agregado','confirmada_na_ferramenta','IGI: accounts_engaged, não agregável'),
 ('accounts_engaged','instagram','metricool','dia','série diária','confirmada_na_ferramenta','IGEV42 Accounts Engaged'),
 ('accounts_engaged','instagram','graph_api','periodo','janela livre','documentada_nao_testada','insights da conta; sem teste com credencial'),
 ('accounts_engaged','facebook','metricool','-','-','nao_disponivel','sem métrica equivalente no catálogo'),
 ('views_account','instagram','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Visualizações'),
 ('views_account','facebook','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Visualizações'),
 ('views_account','instagram','metricool','dia','série diária','confirmada_na_ferramenta','IGEV05 Views'),
 ('views_account','facebook','metricool','dia','série diária','confirmada_na_ferramenta','FBEV49 Page Media View'),
 ('interactions_account','instagram','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Interações com o conteúdo'),
 ('interactions_account','facebook','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Interações com o conteúdo'),
 ('profile_visits_account','instagram','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Visitas'),
 ('profile_visits_account','facebook','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Visitas'),
 ('profile_visits_account','instagram','metricool','-','-','nao_disponivel','IGEV07 Profile Views descontinuada'),
 ('profile_visits_account','instagram','supermetrics','-','-','nao_disponivel','profile_views do IGI mede visualizações de conteúdo, não visitas ao perfil'),
 ('link_clicks_account','instagram','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Cliques no link'),
 ('link_clicks_account','facebook','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Cliques no link'),
 ('link_clicks_account','instagram','supermetrics','periodo','pré-agregado','confirmada_na_ferramenta','IGI: profile_links_taps (cliques por botão de contato)'),
 ('link_clicks_account','instagram','metricool','-','-','nao_disponivel','IGEV10 descontinuada'),
 ('followers_gained','instagram','metricool','dia','série diária','confirmada_na_ferramenta','IGEV43 Followers Gained'),
 ('followers_gained','instagram','supermetrics','dia','últimos 30 dias','confirmada_na_ferramenta','IGI: follower_count, somente últimos 30 dias e sem o dia corrente'),
 ('followers_gained','instagram','meta_insights_csv','-','-','nao_disponivel','a coluna Seguidores é preservada como indicador de definição provisória (followers_flow_provisional)'),
 ('followers_gained','facebook','metricool','dia','série diária','confirmada_na_ferramenta','FBEV47 Page Followers Acquired'),
 ('followers_lost','instagram','metricool','dia','série diária','confirmada_na_ferramenta','IGEV44 Followers Lost'),
 ('followers_lost','instagram','supermetrics','dia','-','confirmada_na_ferramenta','IGI: follows_and_unfollows com quebra por tipo de seguidor'),
 ('followers_lost','facebook','metricool','dia','série diária','confirmada_na_ferramenta','FBEV48 Page Followers Lost'),
 ('followers_flow_provisional','instagram','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Seguidores presente na exportação diária (significado provisório; ver definition_evidence)'),
 ('followers_flow_provisional','facebook','meta_insights_csv','dia','um dia','confirmada_nos_dados','coluna Seguidores presente na exportação diária (significado provisório; ver definition_evidence)'),
 ('followers_stock','instagram','metricool','ponto','LAST','confirmada_na_ferramenta','IGEV01 Followers (último valor)'),
 ('followers_stock','instagram','supermetrics','ponto','-','confirmada_na_ferramenta','IGI: followers_count'),
 ('followers_stock','facebook','metricool','ponto','LAST','confirmada_na_ferramenta','FBEV17 Page Followers (último valor)'),
 ('followers_stock','instagram','meta_insights_csv','-','-','nao_disponivel','exportação não traz estoque')
) t(m,n,c,g,w,a,e)
on conflict (metric_key, network, channel) do nothing;

-- ------------------------------------------------------------ 10. PRIVILÉGIOS (novos objetos seguem o mesmo mínimo privilégio da 005)
revoke all on all tables in schema inst_raw, inst_core, inst_hom from public;
revoke all on all sequences in schema inst_raw, inst_core, inst_hom from public;
revoke all on all functions in schema inst_raw, inst_core, inst_hom from public;
grant select, insert on all tables in schema inst_core to inst_importador;
grant update on inst_core.publication, inst_core.occurrence to inst_importador;
grant usage on all sequences in schema inst_raw, inst_core to inst_importador;
grant execute on all functions in schema inst_core to inst_importador;
grant select on all tables in schema inst_core to inst_homologador;
grant execute on all functions in schema inst_core, inst_hom to inst_homologador;
grant select on all tables in schema inst_raw, inst_core, inst_hom to inst_leitor_admin;
grant execute on all functions in schema inst_core, inst_hom to inst_leitor_admin;

-- ------------------------------------------------------------ 11. Última medição válida considera a publicação canônica
-- Medições de um registro marcado como duplicidade comprovada contam para a publicação canônica; nada é copiado ou apagado.
drop view if exists inst_core.last_valid_measurement;
create view inst_core.last_valid_measurement as
select distinct on (coalesce(p.duplicate_of, m.publication_id), m.metric)
       coalesce(p.duplicate_of, m.publication_id) as publication_id, m.metric, m.value, m.observed_at, m.source, m.quality
from inst_core.measurement m join inst_core.publication p on p.id = m.publication_id
where m.availability = 'observed'
order by coalesce(p.duplicate_of, m.publication_id), m.metric, inst_core.source_level(m.source), m.observed_at desc, m.id desc;
grant select on inst_core.last_valid_measurement to inst_importador, inst_homologador, inst_leitor_admin;

update inst_core.metric_availability set meaning_status = 'provisorio' where metric_key = 'followers_flow_provisional' and meaning_status = 'nao_aplicavel';

-- Evidências empíricas da coluna "Seguidores" (comparação somente leitura em 19/12/2026; ver relatório privado)
insert into inst_core.definition_evidence(metric_key, network, period_description, compared_with, comparable_days, matches_gained, matches_net, divergences, summary, verified_at) values
 ('followers_flow_provisional','instagram','mar/2026','Metricool IGEV43 (conquistados) e IGEV44 (perdidos)',31,31,0,0,'31 de 31 dias coincidem com conquistados; nenhum com conquistados−perdidos',date '2026-12-19'),
 ('followers_flow_provisional','instagram','nov–dez/2026','Metricool IGEV43/IGEV44',35,35,0,0,'35 de 35 dias coincidem com conquistados; nenhum com saldo',date '2026-12-19'),
 ('followers_flow_provisional','instagram','19/11–17/12/2026','Supermetrics IGI follower_count (novos seguidores por dia)',29,29,0,0,'29 de 29 dias idênticos; ferramenta limita a 30 dias',date '2026-12-19'),
 ('followers_flow_provisional','facebook','mar/2025','Metricool FBEV47 (conquistados)',26,26,0,0,'26 de 26 dias coincidem; dias sem valor na ferramenta não comparados',date '2026-12-19'),
 ('followers_flow_provisional','facebook','set/2025','Metricool FBEV47',17,17,0,0,'17 de 17 dias coincidem',date '2026-12-19'),
 ('followers_flow_provisional','facebook','mar/2026','Metricool FBEV47',24,24,0,0,'24 de 24 dias coincidem',date '2026-12-19'),
 ('followers_flow_provisional','facebook','nov–dez/2026','Metricool FBEV47/FBEV48',35,34,8,1,'34 de 35 coincidem com conquistados (8 também coincidem com saldo, quando perdidos=0); a divergência é 18/12, dia ainda em curso na consulta',date '2026-12-19'),
 ('followers_flow_provisional','instagram','2025 (13/12 a 31/12 ainda sem comparação) e anterior','Exportação',0,0,0,0,'Coluna em branco de 01/01 a 12/12/2025 (347 dias): indisponível, não zero; 13–31/12/2025 sem ferramenta comparável',date '2026-12-19')
on conflict do nothing;

-- Situação do inventário (completude do conjunto de publicações), conforme decisões institucionais de 19/12/2026
insert into inst_core.inventory_status(network, kind_family, period_start, period_end, status, basis)
select * from (values
 ('facebook','feed_reel',date '2025-01-01',date '2025-12-31','completo','Decisão institucional: 527 publicações'),
 ('instagram','feed_reel',date '2025-01-01',date '2025-12-31','completo','Decisão institucional: 815 = 343 confirmadas pela API + 472 sem confirmação de autoria'),
 ('facebook','feed_reel',date '2026-01-01',date '2026-12-31','parcial','Decisão institucional: 220 publicações, ano em curso/parcial'),
 ('instagram','feed_reel',date '2026-01-01',date '2026-12-31','parcial','Decisão institucional: 834 publicações, ano em curso/parcial'),
 ('instagram','story',date '2025-01-01',date '2025-12-31','parcial','Decisão institucional: 3.065 stories, valor provisório')
) v(a,b,c,d,e,f)
where not exists (select 1 from inst_core.inventory_status);
grant select on all tables in schema inst_core to inst_homologador, inst_leitor_admin;
grant select, insert on all tables in schema inst_core to inst_importador;
