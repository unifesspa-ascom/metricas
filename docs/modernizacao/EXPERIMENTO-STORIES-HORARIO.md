# Experimento controlado — coleta de stories do Instagram a cada hora (7 dias)

Status: **aprovado tecnicamente; merge aguardando a confirmação da verificação da cota da Meta.** Complementa `PROPOSTA-STORIES-CRON-HORARIO.md` (critérios, definições e reversão).

## 1. Condições
- Coleta horária no **minuto 17** (`17 * * * *`), duração inicial de **7 dias corridos** a partir do merge (D0).
- Limites de alerta do painel preservados: 6 h (atualizada) e 12 h (atenção). Nenhuma alteração em Supabase, automação externa, metodologia do RGI ou fórmulas.
- Preservação integral: nenhum registro, execução ou snapshot existente é alterado (validação do próprio workflow: prefixo idêntico, no máximo +1 execução, ≤ 1 snapshot por story por execução, push comum sem force).

## 2. Linha de base (imediatamente anterior à ativação)
Registrada em **2026-12-18 ~18:30 UTC**, `main` = `1f0a5fa`, cron ainda de 3 h. **Deve ser reconferida no instante do merge** (D0): os números abaixo mudam apenas se houver nova coleta; o commit de referência do inventário e o hash permitem comprovar a preservação depois.

| Item | Valor |
|---|---|
| Inventário `dados/stories.json` | 448.074 bytes · SHA-256 `fa1fffd525e3a6da46cf6edfb6ff68979c1d770fe44d8ddf7fc5baf777cf9ad8` · último commit do arquivo `b84dcfa` |
| Registros | 220 stories · 390 snapshots · 69 execuções (última: 2026-12-18 17:43 UTC, `complete`) |
| Catálogo | `gerado_em` 2026-12-18T17:46:30Z (commit `1f0a5fa`), idêntico ao GitHub Pages |
| Cadência dos últimos 30 dias (cron de 3 h, 8 previstas/dia) | 53 agendadas iniciadas de ~246 previstas (**21,5%**); sucesso do agendamento vinculado = disponibilidade efetiva = **19,9%**; maior intervalo sem coleta válida **28,9 h** (3 intervalos > 24 h); 0 falhas, 0 cancelamentos; 4 coletas parciais (permissão de `views`, código 10) |
| Consumo observado | média 14,0 req/execução (máx. 52) · 25,3 req/dia em média (máx. 70) · 0 erros categoria `service` · 0 execuções no teto interno de 100 |
| Reconciliação Meta × Metricool | 219/215/212 em comum, 222 na união; ausentes do Meta: 3 de 215 (1,4%) |

Para repetir: `python3 scripts/avaliar_cadencia_stories.py --inicio 2026-11-18T00:00:00Z --previstas-por-dia 8 --execucoes <execuções.json>`.

## 3. Evidência sobre os limites reais da Graph API
- **No repositório / nos dados:** nenhuma. O coletor não registra `X-App-Usage` nem `X-Business-Use-Case-Usage`; não há logs com uso percentual. Só há indícios indiretos: 0 erros `service` e 0 execuções no teto interno em 69 execuções.
- **Documentação pública:** as APIs do Instagram seguem limites por *Business Use Case* (BUC), com uso devolvido no cabeçalho `X-Business-Use-Case-Usage` (percentuais `call_count`, `total_cputime`, `total_time` e `estimated_time_to_regain_access`; ver [Rate Limits — Meta](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/)). Fontes secundárias citam a fórmula **4.800 × impressões em 24 h** por conta do Instagram, mas **não confirmei isso na documentação oficial** e há fontes conflitantes: tratar como indicativo, **não como cota comprovada**.
- **Ordem de grandeza (estimativa):** ~410 req/dia na média e ~1.250 no pior dia (§2 da proposta) — mesmo sob um limite conservador de centenas de chamadas por hora, o consumo horário típico (~17 req/hora) fica muito abaixo; mas só o painel do app na Meta confirma.
- **Verificação pendente (responsabilidade do revisor):** conferir no painel do aplicativo na Meta (uso de chamadas / alertas de limite) antes do merge. O merge só ocorre após sua confirmação.

## 4. Estratégia de acompanhamento (D0–D7)
Todos os passos são **somente leitura** (nenhuma coleta, nenhum dado alterado).

| Marco | Ação |
|---|---|
| **D0** (merge) | Reconferir a linha de base (§2); anotar horário do merge; confirmar a 1ª execução `17 * * * *` e o diff do inventário (+1 execução, prefixo idêntico); guardar `git rev-parse` do último commit anterior de `dados/stories.json`. |
| **Diário (D1–D7)** | Rodar o avaliador com `--inicio <D0>` e a cópia `--inventario-anterior` extraída do commit de D0 (`git show <sha>:dados/stories.json`); registrar: previstas × iniciadas × sucesso × publicadas, falhas/cancelamentos, maior intervalo sem coleta válida, sucesso do agendamento × disponibilidade, req/dia, crescimento de `stories.json`, IDs exclusivos Meta/Metricool, `historico_preservado`. Conferir no catálogo do site publicado: `gerado_em`, cartão "Stories do Instagram" (não atrasado), alertas, e que `gerado_em` do Pages = `main`. Conferir quantos commits `chore: atualiza catalogo de fontes` ocorreram no dia (esperado ≤ ~12 por causa de stories). |
| **Gatilhos de alerta imediato** | Qualquer critério de reversão (§5) interrompe o experimento. |
| **D3** | Relatório parcial: tendência dos critérios decisivos; decidir se há ajuste precoce. |
| **D7** | Relatório final com recomendação **manter / ajustar / reverter**. |

## 5. Critérios (resumo; detalhes na seção 7 da proposta)
- **Aprovação definitiva** (todos, nos 7 dias): disponibilidade efetiva ≥ 70%; **sucesso do agendamento automático ≥ 70%, avaliado separadamente da disponibilidade** (só coletas vinculadas a execução agendada; registros manuais ou só do inventário não contam); maior intervalo sem coleta válida ≤ 6 h; 0 intervalos > 12 h e > 24 h; 0 falhas; 0 `success` sem publicação válida; 0 erros `service`; 0 execuções no teto interno; histórico preservado; ≤ 1 snapshot por story por execução; crescimento ≤ 150 KB/dia (informativo).
- **Ajuste** (ex.: cron de 2 h): disponibilidade entre 50% e 70%, ou sucesso do agendamento < 70% com disponibilidade ≥ 70% (o agendador do GitHub é o gargalo, dados ok), ou crescimento > 150 KB/dia, ou intervalo isolado > 12 h.
- **Reversão imediata:** ≥ 2 falhas em 24 h; qualquer intervalo sem coleta válida > 24 h; histórico não preservado; > 1 snapshot por story por execução; erros `service` em 2 execuções seguidas; aviso de limite da Meta (ex.: código 80002 / `estimated_time_to_regain_access` > 0).

## 6. Procedimento de reversão (preserva os dados)
1. Interromper: reverter **somente** o cron de `.github/workflows/update-stories.yml` para `'17 0,3,6,9,12,15,18,21 * * *'` (PR/commit de uma linha; opcionalmente desabilitar o workflow no GitHub até o merge da reversão).
2. **Não** apagar, reescrever ou "limpar" `dados/stories.json`, o histórico nem os snapshots coletados durante o experimento; as coletas já feitas permanecem (são dados válidos).
3. Reverter junto `agendamento_por_dia` (24→8) e os textos em `status-config.json`, e o teste de nota de cadência (720→240), se a reversão for completa; manter o gate do catálogo (inofensivo com cadência de 3 h).
4. Registrar a causa, o horário e o último intervalo observado no relatório.

## 7. Relatório final (modelo)
Previstas · iniciadas · concluídas com sucesso · completas vinculadas ao agendamento / manuais / só no inventário · parciais · falhas e cancelamentos · maior intervalo sem coleta válida · disponibilidade efetiva e sucesso do agendamento (separados) · req/dia (observado) e uso da Meta (n/d, a menos que o painel da Meta seja anexado) · crescimento de `stories.json` · novos IDs exclusivos Meta × Metricool · histórico preservado · número de commits/builds do catálogo · **recomendação: manter, ajustar ou reverter**, com justificativa pelos critérios acima.
