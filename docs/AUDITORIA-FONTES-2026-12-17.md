# Auditoria cruzada das fontes — 17/12/2026

Escopo: quarto trimestre de 2026, 01/10–16/12. Meta Graph API direta = dados/posts.json (atualizado 16/12), dados/contas.json (16/12, 20h40 BRT, v26.0), dados/stories.json (última captura 16/12, 19h44 BRT, v26.0). Metricool = snapshots trimestrais versionados; consulta 17/12 para posts recentes e seguidores confirmou ausência de atualização de posts recentes frente ao snapshot. Supermetrics = consultas Instagram Insights e Facebook Insights em 17/12 e recuperação versionada. Os horários de captura não são idênticos, logo comparação não prova identidade de métricas.

## Inventário de feed e reels

| Rede | Graph | Metricool | Supermetrics | Comuns às três |
|---|---:|---:|---:|---:|
| Instagram | 89 | 86 | 88 | 86 |
| Facebook | 28 | 28 | 30 | 28 |

Instagram: conciliação por ID Graph ou shortcode do permalink (p/reel); o ID Metricool é de outro namespace. 85 dos 86 registros comuns tinham mesma data civil nas três fontes. Facebook: ID exato. Nunca conciliar por texto aproximado ou somar as listas. Colaborações e stories separados.

## Valores dos posts

| Métrica | Graph x Metricool: pares (iguais; diferença até 5% ou 1 unidade) | Graph x Supermetrics: pares (iguais; diferença até 5% ou 1 unidade) |
|---|---|---|
| IG visualizações | 86 (9; 83) | 86 (15; 85) |
| IG alcance | 86 (42; 83) | 86 (51; 85) |
| IG curtidas | 86 (64; 83) | 86 (70; 86) |
| IG salvamentos | 86 (73; 83) | 86 (81; 85) |
| IG comentários | 86 (85; 85) | 86 (85; 86) |
| FB visualizações | 0 — n/d no Metricool bruto | 28 (16; 27) |
| FB compartilhamentos | 19 (14; 16) | 16 (10; 12) |

Tolerância descritiva, não critério para corrigir automaticamente. A divergência concentra-se em posts recentes: post IG Dg-23mMElo8 (15/12) teve 19.879 views Metricool, 26.202 Graph, 26.832 Supermetrics. Na consulta de 17/12 o Metricool ainda devolveu 19.879. Graph não oferece no snapshot atual compartilhamentos IG nem comentários/reações FB para comparação; campos ausentes permanecem n/d. A fonte complementar de visualizações Facebook continua necessária.

## Métricas diárias de conta: Supermetrics x Metricool

- Instagram views: 74/76 dias idênticos; nos dias em comum, 3.063.808 versus 3.063.776 (diferença 32; não inclui 16/12). Alcance diário: 36/37 idênticos, não somável.
- Facebook views do conteúdo: 74/76 dias idênticos; totais em dias comuns 24.908 versus 24.843. Visualizações da página: 75/76 idênticos.
- IG seguidores conquistados: 28/28 dias idênticos; total 2.070 em datas comuns.
- FB total seguidores: 2/76 datas idênticas, apesar de todas dentro de 5%; não misturar séries. 15/12 Metricool 21.512, SM 21.511; 16/12 Meta 21.511, SM 21.512.
- IG total seguidores: 15/12 Metricool 42.788; 16/12 Meta 42.853; 17/12 Supermetrics 42.863 (retratos distintos, não confronto contemporâneo). Graph direta não retornou insights de conta na observação de 16/12.

## Stories Instagram

Meta 210 observados, Metricool 202, 199 IDs em comum. Alcance Meta confirmado vs alcance orgânico Metricool: 199 pares, 0 iguais, 25 dentro de 5%/1 unidade; Metricool maior em 194. Todas as últimas capturas Meta comparadas foram antes de 24h, 89 entre 18h–24h, 62 entre 12h–18h, 37 entre 6h–12h, 11 antes de 6h. Isso indica fotografias em fases diferentes, somado à diferença de escopo total versus orgânico. Cinco stories tinham alcance 0 Metricool e positivo Meta (493, 1173, 1066, 1746, 1673). Não classificar esses zeros como ausência de público. Não comparar impressões de stories do Metricool com views da Graph; não há pareamento semântico confirmado. A coleta atual mantém somente os registros observados.

## Próximas ações

1. Guardar chave canônica IG por shortcode além de ID fonte; conciliar com data e divergência explícita, sem alterar bases consolidadas ou RGI automaticamente.
2. Manter registros de data de captura, comparação de fontes e sinalização de atraso, especialmente para publicações recentes.
3. Testar aumento da frequência de stories e coleta final próxima à expiração; verificar zeros com alcance confirmado/evolução por idade do story. Manter snapshots de origem.
4. Automatizar auditoria somente leitura, sem substituir dados com média ou valor maior arbitrário. Supermetrics eventual, não depender dele em 2027.

Esta auditoria não alterou informações do painel, contratos das fontes ou cálculo do RGI.
