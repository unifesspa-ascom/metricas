# Base institucional de métricas (Entrega 1)

Infraestrutura da base institucional da Ascom/Unifesspa: camadas **bruta (privada, somente inclusão)**, **tratada** e **homologada**.
Nada aqui altera o painel de produção, os coletores ou os workflows de coleta. O Supabase de produção **não** recebe migrações
sem autorização expressa (`institucional/db.py::guard_production`).

## Camadas
| Esquema | Conteúdo | Regra |
|---|---|---|
| `inst_raw` | lotes de importação (hash, período, fonte) e registros brutos | privado, somente inclusão |
| `inst_core` | publicações, medições (histórico), série diária, ocorrências, conciliação manual | nunca exclui; vazio não substitui valor válido |
| `inst_hom` | homologações, retificações, fechamento de períodos | homologado é imutável; mudança = retificação versionada |

## Proteções (testadas em `tests/test_institucional_protecao.py`)
- Nenhuma publicação é excluída; ausência em consulta não muda o registro.
- Mudança de disponibilidade exige evidência e, para arquivada/excluída/colaboração encerrada, motivo; tudo vai ao histórico.
- Medição ausente nunca vira zero (restrição no banco); a "última medição válida" ignora observações ausentes posteriores.
- Valor homologado e período fechado só mudam por `inst_hom.rectify()`, que cria nova versão e preserva a anterior.
- Um registro automatizado não é associado a mais de uma linha manual como correspondência firme (índice único parcial).
- Ocorrências: visibilidade obrigatória (`public` | `administrative`); visão pública só mostra confirmadas/documentadas.

## Testes locais
```bash
python -B -m unittest tests.test_institucional_protecao   # sobe um Postgres temporário; usa psycopg2
```
Sem PostgreSQL/psycopg2 os testes de banco são ignorados (skip).

## Importadores (PR 2/3)
`python -m institucional importar --dsn <banco local/teste> --raiz . [--insights-dir <pasta privada>]`
- Lote bruto preservado (hash, período, registros); **mesmo arquivo = `duplicate_skipped`**; período sobreposto com conteúdo diferente = `overlap_detected`; lacunas de datas = `incomplete_detected`.
- Insights: vazios ficam `unavailable`, negativos preservados; a série vigente usa o lote mais recente **sem apagar o anterior**, e um lote vazio não substitui valor válido.
- Planilha histórica: horários do Pacífico comprovados para posts (convertidos para `America/Belem`, original preservado); **stories não são convertidos** (fuso não comprovado).
- Deduplicação por `shortcode` do link entre planilha, Metricool, colaborações e Graph.
- Colaborações: `collab_third_party`; mesmo colaborador+data+formato **não** prova duplicidade: IDs e links distintos contam individualmente (nota de conferência opcional em `inclusion_note`).
- `impressions` ≠ `views`; `reactions` da planilha fica em `reactions_export` (não homologado).
- `python -m institucional manifesto|verificar`: manifesto com hash dos arquivos históricos, gravado em `.institucional-privado/` (ignorado pelo Git).

## Ajustes da revisão (19/12/2026)
- **IDs do Facebook**: `inst_core.external_identifier` guarda todo ID original; `<página institucional>_<post>` e `<post>` são equivalentes somente para contas listadas em `inst_core.account`. Resultado: FB T3/2026 = 45, T4 = 31, 2026 = 220.
- **Bruto da Graph API**: Facebook e Instagram integralmente preservados (a segunda chamada de `store_raw` reiniciava a numeração).
- **Zeros**: valor bruto preservado; ausente = indisponível; `collection_error` e `unsupported` distintos; `zero_under_investigation` apenas onde há evidência (alcance 0 com curtidas > 0: 4 posts do Instagram, 25/09 a 16/10/2026). Nenhuma outra fonte ou período recebe essa interpretação.
- **Conciliação manual**: classes `identidade_comprovada` (só por ID/link), `metricas_exatas`, `provavel`, `ambigua`, `sem_correspondencia`, `informacao_insuficiente`. Nada é homologado automaticamente.
- **Hierarquia de fontes** (`inst_core.source_hierarchy`, visão `last_valid_measurement`): 1 Meta Insights/Graph API · 2 Supermetrics/Metricool · 3 levantamentos manuais · 4 relatórios consolidados. Fonte oficial sem valor não elimina o valor válido de outra fonte.
- **Papéis e publicação** (migração 005), **backup/restauração**, custos: ver `IMPLANTACAO.md` e `SUPABASE.md`.
- Comentários: `comments_state` (`enabled|disabled|unavailable|unknown`) + `comments_observed_at` (o `is_comment_enabled` aprovado). O coletor de produção **não** foi alterado.
