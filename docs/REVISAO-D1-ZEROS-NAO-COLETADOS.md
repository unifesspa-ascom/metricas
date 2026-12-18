# Revisão da D1 — zeros não coletados (N/D)

Substitui a regra anterior (`2214caf`), que convertia zero em n/d por **contradição interna** do registro
(outras interações > 0) em **qualquer** ano/trimestre. Esse critério foi removido.

## Regra atual
`flagUncollectedZeros` só converte um zero em n/d (em memória; arquivos históricos intactos) quando
**grupo + métrica + trimestre** constam como `comprovado` em `UNCOLLECTED_REGISTRY` (`historico/interface/app.js`),
com evidência documental citada. Outras interações positivas **não** são prova. Zero fora do registro, ou em
entradas `pendente`, permanece zero. Valores positivos nunca são alterados.

## Entradas
| id | grupo | métrica | períodos | status |
|---|---|---|---|---|
| fb-views-2024-q1-q2 | Facebook | views | 2024 Q1–Q2 | comprovado |
| igp-views-2024-q1-q2 | Instagram feed | views | 2024 Q1–Q2 | comprovado |
| igs-views-2024-q1-q2 | Instagram stories | views | 2024 Q1–Q2 | comprovado |
| fb-views-2024-q3 | Facebook | views | 2024 Q3 | pendente (112 zeros, mas há registros com valor > 0) |
| igs-views-2024-q3 | Stories | views | 2024 Q3 | pendente (trimestre atravessa a adoção do Views) |
| fb-impressions-all | Facebook | impressions | todos | pendente (sem documentação de não coleta na planilha) |
| igs-reach-2024 | Stories | reach | 2024 Q1–Q4 | pendente (alcance sempre existiu; zero pode ser legítimo) |

Evidência das entradas comprovadas: Meta, "Introducing Views to simplify content"
(https://creators.facebook.com/blog/introducing-views-to-simplify-content) — Views substituiu Impressions/Plays
(Instagram e, depois, Facebook, ambos em 2024; datas exatas não verificadas na página). Nos dados, nesses
trimestres **100% dos registros** têm views = 0, e valores positivos aparecem só a partir de IG 2024 Q3 / FB 2024 Q4.

## O que NÃO foi possível validar
A documentação da Meta prova que a métrica não existia na plataforma no período; **não** prova como a planilha
oficial foi preenchida (ela não está no repositório; README diz que zero é valor informado). Pede-se à Ascom
confirmar as entradas `comprovado` e a origem das `pendente`. Para promover uma entrada pendente basta
mudar `status` e citar `evidence` — sem isso, nada é convertido (há teste).
