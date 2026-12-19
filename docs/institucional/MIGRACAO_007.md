# Migração 007 — search_path fixo (proposta, não aplicada)

**Motivo:** o verificador de segurança do Supabase aponta `function_search_path_mutable` nas 28 funções dos esquemas `inst_*`.

**O que faz:** `ALTER FUNCTION … SET search_path = pg_catalog, inst_core, inst_hom, inst_raw, pg_temp` em todas as funções (laço sobre `pg_proc`). Não altera corpo, resultado, volatilidade, `SECURITY` nem privilégios.

**Ordem:** deve ser o último arquivo, pois `create or replace` das migrações 002/004/005/006 zera a configuração. É idempotente.

**Testes:** `tests/test_institucional_search_path.py` (todas as funções fixadas; reaplicar as migrações mantém configuração e ACL idênticas; funções operam com `search_path` de sessão hostil) + suíte completa.

**Estado:** aplicação no Supabase depende de autorização expressa.

## Inventário × existência de dados

`inventory_status` registra a **classificação metodológica** do inventário (completo/parcial) decidida institucionalmente; **não prova** que os dados foram importados. Enquanto não houver publicações, `consolidate_publications` devolve `inventario_vazio` (validado em produção, com reversão), e nenhum valor é exibido. A coluna `basis` cita contagens oficiais como justificativa da decisão, não como contagem do banco.

## Índices (alertas de desempenho, nível INFO)

- 14 chaves estrangeiras sem índice de cobertura: recomenda-se criar índices nelas **antes ou logo após a importação** (principalmente `measurement.batch_id`, `daily_activity.batch_id`, `period_metric.batch_id`, `publication.duplicate_of`), pois consultas de reversão por lote e verificações de integridade usam essas colunas. Tabelas pequenas (`rectification`, `batch_event`, `publication_link`) são opcionais.
- 3 índices "sem uso": **manter**. O banco está vazio, então o alerta não tem valor estatístico; reavaliar após alguns meses de uso real.
