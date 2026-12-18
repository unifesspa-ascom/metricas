# D1 — zeros não coletados (N/D): histórico e retirada

## Situação atual: retirada
Com o recorte temporal institucional (somente dados a partir de 1º/jan/2025), os zeros que a D1 tratava
(visualizações de 2024 Q1–Q2 em Facebook, Instagram feed e stories) deixaram de ser exibidos. A função
`flagUncollectedZeros`, o registro `UNCOLLECTED_REGISTRY` e seus testes foram removidos; os dados de
2024 continuam intactos nos arquivos de `historico/data/`.

## O que a revisão da D1 (commit `9fc5bbe`) havia estabelecido
- A regra por contradição interna (outras interações > 0) foi descartada: não prova ausência de coleta.
- Só havia conversão para n/d em (grupo, métrica, trimestre) com evidência documental citada:
  visualizações em 2024 Q1–Q2 (Meta: "Introducing Views to simplify content"), 100% dos registros do trimestre
  com zero. Entradas sem comprovação ficaram pendentes (impressões do Facebook, alcance de stories 2024,
  visualizações 2024 Q3).
- Impacto medido: 6 indicadores por trimestre (visualizações de 2024 Q1 e Q2 nas três bases); 489 de 495 idênticos.

## Pendente de validação institucional
A documentação da Meta prova a indisponibilidade da métrica na plataforma, mas **não a forma como a planilha
oficial foi preenchida**. A confirmação da origem das planilhas históricas depende da Ascom. Em 2025 em diante
permanecem como informadas na planilha as impressões do Facebook (zero em todos os registros); se a Ascom confirmar que são campos não coletados, uma regra restrita a
período e métrica poderá ser reintroduzida.
