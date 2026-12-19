# Migração 008 — índices das chaves estrangeiras (proposta, não aplicada)

Origem: alerta `unindexed_foreign_keys` (14 chaves). Antes de propor, cada chave foi comparada com os índices existentes (primários, únicos e comuns, simples ou compostos), exigindo que a coluna seja **prefixo** do índice. Os 14 casos não têm cobertura (por exemplo, `daily_activity.batch_id` aparece apenas na 5ª posição de uma restrição única, o que não atende a buscas por lote).

Contexto: as tabelas são protegidas contra `update`/`delete`, então o custo dos índices é só na inserção (importação em lote, volume de dezenas de milhares de linhas), e a verificação de integridade das chaves ao excluir/alterar o pai nunca ocorre. O benefício é nas **consultas**.

## Recomendados (8)
| Índice | Justificativa |
|---|---|
| `measurement(batch_id)` | Maior tabela (~51 mil linhas após a importação). Rastreio e conferência por lote de importação, e verificação "o que veio deste lote". |
| `daily_activity(batch_id)` | Idem, para indicadores diários de conta; a restrição única existente só ajuda quando o prefixo (rede, data, métrica, fonte) é informado. |
| `period_metric(batch_id)` | Mesmo padrão de rastreio por lote; tabela pequena, custo desprezível. |
| `manual_record(batch_id)` | Conciliação das planilhas manuais por lote. |
| `availability_history(publication_id)` | Histórico de disponibilidade consultado por publicação (última medição válida, auditoria); sem índice cada consulta varre a tabela. |
| `publication(duplicate_of)` parcial (`duplicate_of is not null`) | Consultas e filtros de duplicidade comprovada; parcial porque a maioria é nula (hoje 0 comprovadas), então o índice fica minúsculo. |
| `duplicate_finding(publication_b)` | A restrição única cobre apenas o lado A; consultar suspeitas pelo lado B exige índice próprio. |
| `publication_link(publication_b)` | Idem para vínculos (feed/reel/story, componentes de carrossel): consulta simétrica. |

## Adiados (6), com motivo
`manual_audit_finding(manual_record_id)`, `manual_audit_finding(publication_id)`, `rectification(old_id)`, `rectification(new_id)`, `homologation(supersedes_id)`, `batch_event(batch_id)`: tabelas pequenas (dezenas ou centenas de linhas) e consultadas por chave primária ou por varredura curta; o índice não traria ganho mensurável. O alerta INFO continuará listando-as; reavaliar com `pg_stat_user_tables` após meses de uso. O teste `test_fks_sem_indice_sao_apenas_as_adiadas` impede que uma nova chave sem cobertura passe despercebida.

## Índices existentes sem uso (3)
`publication_shortcode_idx`, `external_identifier_pub_idx`, `external_identifier_raw_idx`: mantidos por decisão (banco ainda vazio).

**Estado:** não aplicada. Aplicação depende de autorização expressa.
