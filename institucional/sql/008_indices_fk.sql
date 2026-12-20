-- 008: índices de cobertura para chaves estrangeiras (alerta unindexed_foreign_keys).
-- Só cria índices (create index if not exists); não altera dados, funções nem privilégios.
-- Verificado antes: nenhum índice existente (simples ou composto) tem estas colunas como prefixo.
-- Justificativas individuais em docs/institucional/MIGRACAO_008.md.

create index if not exists measurement_batch_idx            on inst_core.measurement (batch_id);
create index if not exists daily_activity_batch_idx         on inst_core.daily_activity (batch_id);
create index if not exists period_metric_batch_idx          on inst_core.period_metric (batch_id);
create index if not exists manual_record_batch_idx          on inst_core.manual_record (batch_id);
create index if not exists availability_history_pub_idx     on inst_core.availability_history (publication_id);
create index if not exists publication_duplicate_of_idx     on inst_core.publication (duplicate_of) where duplicate_of is not null;
create index if not exists duplicate_finding_pub_b_idx      on inst_core.duplicate_finding (publication_b);
create index if not exists publication_link_pub_b_idx       on inst_core.publication_link (publication_b);
