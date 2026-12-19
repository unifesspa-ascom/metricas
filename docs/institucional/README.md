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
- Colaborações: `collab_third_party`; mesmo colaborador+data+tipo com IDs distintos → `inclusion_status='under_review'` (fora dos totais até conferência).
- `impressions` ≠ `views`; `reactions` da planilha fica em `reactions_export` (não homologado).
- `python -m institucional manifesto|verificar`: manifesto com hash dos arquivos históricos, gravado em `.institucional-privado/` (ignorado pelo Git).
