-- Elegibilidade de inclusão no inventário (colaboração duvidosa fica "em revisão", nunca é apagada).
alter table inst_core.publication add column if not exists inclusion_status text not null default 'included'
  check (inclusion_status in ('included','under_review','excluded'));
alter table inst_core.publication add column if not exists inclusion_note text;
