# Auditoria de 20/12/2026 — Stories, datas de coleta, Status das coletas, Graph API e PR #44

Somente leitura: nenhum dado, coletor, agendamento, banco ou frequência foi alterado. No Supabase `clipping-unifesspa` foram feitos apenas `SELECT` das datas e contagens de sincronização.

## 1. Stories do Instagram, T3/2026 — paridade e zeros
| Camada | Registros | Respostas = 0 | Respostas = 1 | Soma |
|---|---|---|---|---|
| Arquivo histórico `historico/data/instagram-stories.json` | 425 | 420 | 5 | 5 |
| Interface (aba Stories, produção) | 425 | 420 | 5 | 5 (cartão Resumo) |
| CSV exportado (produção) | 425 | 420 | 5 | 5 |
| XLSX exportado (produção) | 425 | 420 | 5 | 5 |
| Relatório (Stories do Instagram) | 425 (apenas contagem) | — | — | o relatório não exibe respostas |

Paridade confirmada entre arquivo, interface, CSV e XLSX; no relatório a contagem (425) confere.

**Procedência dos zeros.** O manifesto declara: "Zeros representam valores explicitamente informados na planilha; campos vazios são n/d". Nenhum dos 425 registros tem `replies` nulo; cada um carrega a célula de origem (`provenance.metric_cells.replies`, coluna I da aba "Instagram Stories" de `Unifesspa_RedesSociais_2024-2026.xlsx`, SHA-256 `c30fa85c…`, importada em 14/11/2026). Os valores não foram alterados.

**Observações para conferência na origem (sem alterar valores):**
- Todos os 1.186 stories de 2024 T1–T3 têm respostas = 0, e o primeiro registro com resposta é de 03/12/2024: a métrica provavelmente não era capturada antes disso.
- A proporção de stories com resposta cai de 62/242 (jan/2026) para 3/98 (jul), 1/151 (ago) e 1/176 (set). A queda a partir de julho/2026 coincide com o período do defeso eleitoral e deve ser investigada, **sem atribuição automática de causalidade** (também podem influir restrições de interação, arquivamentos, configurações distintas de comentários e respostas, mudanças da plataforma ou da exportação).
- Metodologia: sem a planilha-fonte original no repositório, não é possível distinguir "zero real" de "zero preenchido pela exportação" para esses meses.

## 2. "Última coleta: n/d" em períodos históricos
Quatro datas distintas existem e não devem ser confundidas:
| Data | Significado | Valor para os períodos históricos |
|---|---|---|
| Publicação | `date`/`published_at` de cada registro | conhecida (por registro) |
| Coleta | quando a fonte foi consultada | **desconhecida**: a planilha consolidada não registra |
| Importação | quando a planilha entrou no repositório | 14/11/2026 (`manifest.imported_at`) |
| Atualização do arquivo | último commit do arquivo | 14/11/2026 13:23 BRT (único commit) |

O painel só preenche "Última coleta" com `collected_on` de um snapshot Metricool do trimestre ou `fileUpdatedOn` do inventário Meta (`app.js`, `status.lastCollectionAt`). Para 2024 T1 a 2026 T3 (planilha) nenhuma das duas existe, daí o "n/d". Não é falha de coleta.

**Proposta (PR próprio, não incluída neste PR):** substituir o texto por "Coleta histórica: data não informada na planilha · importada em 14/11/2026", preservando a condição desconhecida (nunca inventar uma data de coleta).

## 3. Status das coletas — as cinco fontes em atenção (catálogo de 20/12 01:58 BRT)
Reavaliado com o catálogo de 20/12 09:14 BRT: **uma recuperou; quatro seguem em atraso crítico**. As 15 fontes: 11 atualizadas, 4 em atenção.

| # | Fonte | Situação agora | Última execução válida | Causa (confirmada / hipótese) | Impacto nos indicadores | Solução recomendada |
|---|---|---|---|---|---|---|
| 1 | Stories do Instagram (Meta) | **Recuperada** (última 20/12 09:14 BRT) | 20/12 12:14 UTC | O agendador do GitHub não dispara todos os ciclos de 3 h: 58 execuções em 30 dias (esperadas ~240), todas com sucesso; maior intervalo 28,9 h, mediana de 7,2 h nos últimos 7 dias. **O sucesso das execuções não comprova que nenhum Story tenha sido perdido: a completude do inventário continua não verificada, sobretudo diante dos intervalos prolongados** | perda não comprovada nem descartada; o painel mostra "atraso" quando o intervalo passa de 6 h | manter 3 h; considerar gatilho redundante (ver §5) |
| 2 | Resumos de stories do Instagram (Supabase) | Atraso crítico | 17/12 08:43 BRT | Sincronização feita pela automação externa diária; arquivos Metricool do Instagram foram atualizados em 18 e 19/12, mas o resumo do Supabase ficou em 219 registros (última data 16/12). **Causa exata não confirmada** (sem acesso aos registros da automação) | aba Stories do Instagram T4 mostra 219 registros até 16/12; stories de 17–20/12 ausentes nessa fonte | equipe verificar a etapa de sincronização Supabase da automação (execução, credencial, erro silencioso) |
| 3 | Stories do Facebook (Metricool) | Atraso crítico | 16/12 (arquivo `collected_on`, único commit) | etapa 4 da automação não atualizou o arquivo desde a integração manual de 16/12 (diagnóstico de 18/12 inalterado) | Facebook T4 sem stories posteriores a 15/12; ausência não prova ausência de publicações | verificar etapa 4 da automação |
| 4 | Resumos de stories do Facebook (Supabase) | Atraso crítico | 16/12 16:27 BRT | depende da mesma etapa 4 (arquivo e Supabase idênticos) | idem | idem |
| 5 | Resumos do Indicador RGI (Supabase) | Atraso crítico | 17/12 08:46 BRT | sincronização do RGI parou junto com a do item 2 | RGI exibe o último resumo válido (17/12); depende também dos stories (itens 2 e 4) | restabelecer a sincronização; recalcular o resumo após isso |

Observações: as demais etapas da automação (publicações, stories IG, conta, estratégia, demografia, público) atualizaram em 19/12, o que indica que a automação executa, mas as etapas que gravam no Supabase e a de stories do Facebook não avançam. Os atrasos não são "falha confirmada" conforme a regra do painel.

## 4. Consumo da Graph API (atualizado)
Últimas 24 h (5 execuções, 10 respostas, cobertura integral): maior uso 1% (casos `instagram` e `pages`; `app` e `page` sem cabeçalho = N/D). Em todas as 8 execuções instrumentadas o máximo foi 1%. **Isso descreve apenas essas medições; não comprova disponibilidade permanente nem folga em outros momentos.** Muito abaixo dos limites internos (50%/80%). Intervalos reais das últimas 7 dias: 19 execuções, mediana 7,2 h, máximo 23,9 h.

## 5. PR #44 (cron horário) — recomendação
Estado: aberto, base `main`, 14 arquivos; conflito de merge apenas em `tests/test_shell_e1.cjs` (lista de exceções), sem outros conflitos.
**Recomendação: não mesclar agora e não alterar a frequência.** Fundamento: (1) o gargalo observado não é consumo (1%) e sim a entrega do agendador do GitHub: o cron de 3 h entrega ~25% dos ciclos; passar para 1 h aumentaria as tentativas, mas sem garantia de cadência real; (2) o ganho de resolução para stories (24 h de vida) só vale se a cobertura efetiva melhorar, o que o experimento de 7 dias do próprio PR mede; (3) o PR inclui lógica de coalescência do catálogo que merece rebase e revisão sobre a `main` atual; (4) há prioridades obrigatórias antes (Status, backup, institucional). Caminho: quando autorizado, atualizar o #44 com a `main` (resolver o único conflito), rodar o experimento de 7 dias com os critérios do PR e decidir com dados; alternativa complementar a avaliar: gatilho redundante (ex.: segundo agendamento deslocado) sem aumentar a frequência nominal.

## 6. Observações de conceito
Publicação, coleta, importação e atualização do arquivo são datas conceitualmente distintas e devem permanecer separadas em toda a interface e documentação. O cronograma do planejamento é **proposta**, sujeita à revisão após a auditoria de aproveitamento das métricas.
