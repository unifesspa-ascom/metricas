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
