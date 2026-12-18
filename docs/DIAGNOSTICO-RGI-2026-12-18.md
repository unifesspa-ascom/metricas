# Diagnóstico do total do RGI (IN.PDI.82) — sem alteração de cálculo

Data-base: 18/12/2026. **Nada foi alterado** na metodologia, em `scripts/rgi_snapshot.py`, em
`historico/interface/rgi.js` ou no Supabase. A saída de `rgi_snapshot.py` foi comparada antes e depois
das alterações desta etapa e é **idêntica**. Este documento apoia uma decisão institucional (D3).

## 1. O que o "Total de registros observados" soma hoje

Cada ID distinto por rede, por data de publicação, somando feed, reels e stories das duas redes e de
fontes de naturezas diferentes (histórico consolidado, Metricool, Meta Graph API).

| Ano | Total | Stories | Feed e reels | Dos quais: stories do Facebook sem ID original |
|---|---:|---:|---:|---:|
| 2025 | 4.407 | 3.065 | 1.342 | 0 |
| 2026 | 3.121 | 2.172 | 949 | 218 |

2026 por trimestre: Q1 952 · Q2 922 · Q3 689 (consolidados, planilha) · **Q4 558 (parcial, até 17/12,
cerca de 85% do trimestre, 4 fontes distintas)**. Em 2025: Q1 1.115 · Q2 1.042 · Q3 1.001 · Q4 1.249.

## 2. Pontos que afetam a leitura do total (comprovados)

1. **Cobertura desigual:** Q4/2026 é parcial e vem de fontes de coleta; Q1–Q3 vêm da planilha consolidada.
2. **Stories do Facebook sem ID** (218 em Q4/2026) entram no total; a própria fonte avisa que não cobre
   republicações. Não há como provar duplicidade nem completude por ID.
3. **Stories são ~70% do total** (2.172 de 3.121): o total é sensível à forma de coleta de stories.
4. A mesma ação publicada nas duas redes conta duas vezes (já informado na página; é decisão de método).
5. O texto da página já afirma que o total não equivale ao resultado do IN.PDI.82.

## 3. Alternativas e impacto numérico (2026 contra 2025)

| Alt. | Descrição | 2026 | 2025 | Variação |
|---|---|---:|---:|---:|
| A | **Status quo** (total atual) | 3.121 | 4.407 | −29,2% |
| B | Manter o total e destacar dois subtotais: feed+reels e stories | 949 + 2.172 | 1.342 + 3.065 | −29,3% e −29,1% |
| C | Excluir do total os stories do Facebook sem ID | 2.903 | 4.407 | −34,1% |
| D | Comparar só trimestres consolidados (Q1–Q3) e mostrar Q4 à parte como "observado parcial" | 2.563 (Q1–Q3) + 558 (Q4 parcial) | 3.158 (Q1–Q3) | −18,8% |
| E | Total de feed+reels apenas, stories como informação complementar | 949 (Q1–Q3: 831) | 1.342 (Q1–Q3: 911) | −29,3% (Q1–Q3: −8,8%) |

Leitura: a queda de 29,2% da alternativa A mistura **trimestre incompleto** e **mudança de fonte**; sob
o recorte comparável (D, Q1–Q3) a diferença é de −18,8%, e só em feed+reels (E, Q1–Q3) é de −8,8%. As
alternativas **não mudam nenhum dado**, apenas qual número é apresentado como destaque.

## 4. Riscos de cada alternativa

- **B:** menor risco (não altera cálculo, só apresentação); mantém o total como está.
- **C:** retira um registro observado do total; exige regra escrita sobre stories do Facebook.
- **D:** exige definir "consolidado" versus "observado" no resultado; muda o que é apresentado como anual.
- **E:** altera a definição do indicador (exclui stories); depende da ficha oficial do IN.PDI.82.

## 5. Informação necessária para decidir

A ficha oficial do IN.PDI.82 (não consta do repositório) definindo: quais canais e formatos contam;
se stories entram; se inserções por rede contam separadamente; e qual cobertura mínima de um trimestre
permite usá-lo como resultado. Recomendação técnica, sujeita à sua decisão: **B primeiro** (sem risco
metodológico), depois D/E conforme a ficha.
