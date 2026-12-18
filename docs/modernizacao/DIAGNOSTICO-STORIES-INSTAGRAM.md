# Diagnóstico — coleta de stories do Instagram (Meta Graph API, GitHub Actions)

Data: 18/12/2026. Somente leitura: nenhum coletor, workflow ou dado foi alterado, nenhuma coleta real foi executada, os limites de 6 h/12 h do painel permanecem.

## 1. Pergunta
O workflow `update-stories.yml` prevê 8 execuções por dia (cron `17 0,3,6,9,12,15,18,21 * * *`). Quantas ocorrem, por que, e o que isso custa em dados?

## 2. Evidências (histórico completo: 12/11 a 18/12/2026, 66 execuções)

| Medida | Valor |
|---|---|
| Execuções registradas | 66 (64 `schedule` + 2 `workflow_dispatch`), **todas com sucesso** |
| Falhas / cancelamentos / substituídas / puladas | **0 / 0 / 0 / 0** |
| Dias de janela / execuções agendadas previstas | 35,7 / ~286 |
| Execuções agendadas realizadas | 64 (**22%**) |
| Execuções duplicadas no mesmo horário | 0 |
| Atraso de início sobre o horário previsto (execuções que ocorreram) | mediana 86 min, p90 154 min, máx. 178 min |
| Intervalos entre execuções agendadas | 61 acima de 6 h, 37 acima de 12 h, **3 acima de 24 h** (máx. 28,9 h) |
| Intervalos > 24 h | 01→02/12 (24,4 h), 02→03/12 (28,9 h), 03→04/12 (24,7 h) |
| Execuções por dia (BRT), últimos dias | 1 a 3 |
| Duração de uma execução | mediana 22 s, máx. 50 s; no máximo 52 de 100 requisições permitidas |

Horários de início agrupados (UTC): concentrados em 06–09 h e 19–22 h; os horários de 3, 12 e 15 h UTC praticamente nunca disparam (atendimento por horário previsto: 03 h 0%, 12 h 0%, 06 h 14%, 21 h 17%).

## 3. Causas
**Confirmadas pelos dados**
1. **Não é falha do coletor** (0 falhas, 0 cancelamentos) e **não é concorrência**: o grupo `instagram-stories-<repo>` é exclusivo deste workflow, com `cancel-in-progress: false`; nenhuma execução foi enfileirada, substituída ou duplicada. Os demais workflows têm grupos próprios.
2. **A configuração do cron está correta e já evita o minuto :00** (usa :17). Os 8 horários existem; o que falta é o disparo.
3. As execuções agendadas **não são disparadas pelo GitHub** em ~78% dos horários e, quando são, começam com atraso mediano de ~1 h 26 min.

**Hipóteses (não verificáveis daqui)**
- O agendador do GitHub Actions é "melhor esforço": segundo a documentação citada em materiais de terceiros, execuções agendadas em períodos de alta demanda podem ser atrasadas ou até descartadas, sem registro nem alerta ([discussão da comunidade](https://github.com/orgs/community/discussions/27130), [artigo](https://hackernoon.com/your-github-actions-cron-job-can-disappear-without-failing)). Incidentes de atraso também foram reportados na [página de status](https://www.githubstatus.com/). Não localizei na documentação oficial uma garantia de entrega; conferir "Events that trigger workflows" antes de decidir.
- O repositório tem pouca atividade humana; o GitHub também desativa agendamentos após 60 dias sem atividade, o que **não** ocorreu aqui (as execuções continuam).
- Descarte parece correlacionado a horários de maior carga; os dados mostram atendimento muito desigual entre horários, coerente com isso, mas não prova a causa interna.

## 4. Impacto em dados — perda de stories
Stories do Instagram permanecem visíveis por cerca de 24 h; a coleta lista apenas stories ainda ativos. Assim, uma lacuna maior que 24 h entre execuções **pode** perder stories.
- **Margem observada:** tempo entre a publicação e a 1ª observação: mediana 8,5 h, p90 16,5 h, **máx. 19,4 h**; 53 de 219 stories (24%) foram vistos pela primeira vez após mais de 12 h. Nenhum passou de 24 h (os perdidos não aparecem aqui). A margem para a expiração é de apenas ~4,6 h no pior caso.
- **Quantidade de observações por story:** 69 só 1 vez, 148 de 2 a 3, 2 mais de 3. Métricas por story dependem do momento da observação; poucas observações reduzem a precisão da evolução, não a existência do story.
- **Teste de perda contra fonte independente.** O Metricool lista os mesmos IDs de story. Em 215 stories do Metricool publicados desde 11/11, **212 existem no inventário da Meta e 3 não** (1,4%): 16/11 (13 impressões; próxima execução 2 h depois), 27/11 (14 impressões; execução 8,4 h depois) e 03/12 (16 impressões; execução 17,3 h depois). **As três foram publicadas com execução seguinte dentro de 24 h**, portanto **a perda não é explicada pelas lacunas de agendamento** (hipóteses: stories removidos/arquivados rapidamente ou omitidos pela listagem da API; baixo alcance em todos). Há ainda 7 stories só na Meta (11–13/11), anteriores à cobertura do Metricool.
- **Conclusão:** nenhuma perda atribuível à lacuna foi comprovada, mas o risco existe e cresce: os três intervalos > 24 h (01 a 04/12) ocorreram em dias com 3, 18 e 8 stories; não se sabe se algum story desses dias, publicado e expirado dentro da lacuna, escapou (o teste acima não encontrou nenhum, o que é tranquilizador, e não prova ausência).

## 5. Recuperação de registros ausentes
- Stories expirados **não podem ser recuperados pela Graph API**. 
- **Existência, data/hora e métricas finais** de stories ausentes podem ser recuperadas pelo **Metricool** (`metricool-stories-AAAA-qT.json`, atualizado diariamente às 08h), que já traz o mesmo ID. Foi assim que as 3 ausências foram identificadas. Sem permalink/ID de captura Meta, mas com impressões, alcance, toques e saídas.
- Proposta de rotina de reconciliação (futura, apenas leitura): comparar IDs do Metricool com `dados/stories.json` e registrar os ausentes em relatório do catálogo, sem inventar linhas no inventário da Meta.

## 6. Alternativas para uma coleta regular
Critérios: confiabilidade, custo, segurança, manutenção, limites de API, duplicidade. O coletor já é idempotente por execução (a validação exige exatamente 1 execução nova e no máximo 1 snapshot novo por story por execução); execuções adicionais apenas aumentam o número de snapshots, sem duplicar stories.

| Alternativa | Confiabilidade | Custo | Segurança | Manutenção | Limites/duplicidade |
|---|---|---|---|---|---|
| **A. Manter o cron e aumentar a redundância** (ex.: 12–16 horários/dia, minutos "estranhos" como :43/:07) | Média: ganha por probabilidade, não por garantia. Dobrar horários dobraria execuções, mas o atendimento atual é ~22% de forma irregular | Zero | Sem novas credenciais | Mínima | ≤ 52 req/execução; 16/dia ≈ 830 req/dia, a validar contra a cota da Meta; mais snapshots por story, sem duplicar stories |
| **B. Agendador externo chamando `workflow_dispatch`** (ex.: Cloudflare Workers Cron Triggers, cron-job.org, Google Cloud Scheduler) | Alta: disparo no horário; a execução continua no GitHub (fila ainda pode atrasar minutos) | Gratuito ou centavos | Exige token com permissão `actions:write` no repositório (fine-grained, restrito a este repo, guardado no agendador) — superfície nova | Média: mais um sistema e um segredo para rotacionar | Disparo duplo é seguro (concorrência do workflow serializa) |
| **C. Supabase Cron** (`pg_cron` + `pg_net` chamando a API do GitHub `workflow_dispatch`, token no Vault) | Alta: pg_cron é determinístico; hoje as extensões `pg_cron` e `pg_net` estão **disponíveis, mas não instaladas**; `supabase_vault` está instalado | Dentro do plano já usado | Token do GitHub no Vault do projeto; **o projeto Supabase é compartilhado com outro sistema (`clipping-unifesspa`)** — mistura responsabilidades e aumenta o raio de impacto | Média: sem logs de GitHub integrados; falha de pg_net silenciosa se não monitorada | Idem B |
| **D. Supabase Cron + Edge Function executando o coletor inteiro** (token da Meta guardado no Supabase; gravação em tabela, não no repositório) | Alta e independente do GitHub | Dentro do plano | Move o segredo da Meta para o Supabase; maior mudança | **Alta**: reescrever o coletor em TypeScript/Deno, migrar inventário e validações, alterar o painel | Reescrita ⇒ risco de divergência de métricas e duplicidade |
| **E. Runner/VM próprio com cron do sistema** | Alta enquanto a máquina estiver de pé | Custo de infraestrutura | Segredo do GitHub no runner | Alta (manutenção, atualização, monitoração) | — |
| **F. Reforçar a cobertura pelo Metricool** (já diário, 08h) | Complementar, não substitui: métricas finais, sem Graph IDs | Já pago | Sem novos segredos | Baixa | Recupera existência e métricas finais, não o histórico de observações intradiárias |

**Recomendação (para decisão, sem implementar agora):**
1. Curto prazo, sem custo: **A** (mais horários e minutos menos disputados) combinada com **F** como rede de segurança/reconciliação.
2. Se a regularidade for requisito (ex.: ≥ 6 observações/dia de forma previsível): **B ou C**, em que o agendador só dispara o workflow existente por `workflow_dispatch`. Entre B e C, preferir **B** com agendador dedicado, para não acoplar a coleta ao banco compartilhado do Clipping; C só se a equipe aceitar essa dependência. Em qualquer caso, token fine-grained restrito a `actions:write` neste repositório, expiração periódica e monitoramento do catálogo (já existente) para detectar silêncio.
3. **D** só se houver decisão de sair do GitHub Actions; é uma migração, não um ajuste.
4. Manter o painel como está: ele já classifica o atraso como "atraso", não como falha, e mostra a cadência observada.

Pendências para decidir: cota efetiva de requisições da Meta para o aplicativo (conferir no painel da Meta), aceite do risco do token no agendador externo e quem seria o responsável pela rotação.
