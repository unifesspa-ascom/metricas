# Proposta — coleta de stories do Instagram a cada hora (para revisão; não publicada)

Branch exclusiva `claude/stories-cron-horario`. Nenhuma mudança no coletor (`scripts/update_stories.py`), nas validações do workflow, nos dados, nos limites do painel (6 h / 12 h) nem na metodologia do RGI. Sem agendador externo e sem Supabase Cron.

## 1. O que a proposta muda
| Arquivo | Mudança |
|---|---|
| `.github/workflows/update-stories.yml` | somente o cron: `17 0,3,6,9,12,15,18,21 * * *` → **`17 * * * *`** (24 execuções/dia, minuto 17, longe do início da hora) + comentário |
| `.github/workflows/catalogo.yml` + `scripts/decidir_publicacao_catalogo.py` | mantém "Observar stories do Instagram" em `workflow_run`, mas um passo novo **coalesce** os commits (§4a): falha/cancelamento/recuperação publicam na hora; sucessos de rotina, no máximo a cada 2 h |
| `historico/interface/status-config.json` | `agendamento_por_dia` 8→24 e textos "a cada hora" (só para a nota de cadência; os limites 6 h/12 h não mudam) |
| `scripts/avaliar_cadencia_stories.py` + testes | avaliador somente-leitura (cobertura de agendamento × efetiva, intervalos entre coletas **válidas** incluindo bordas da janela) — §7 |

## 2. Consumo da Graph API: quatro grandezas que não se misturam
| # | Grandeza | Valor | Origem / confiabilidade |
|---|---|---|---|
| a | **Orçamento interno por execução** (`REQUEST_BUDGET=100`, `PAGE_BUDGET=5`) | 100 requisições/execução | Trava de segurança do **nosso** coletor. **Não é cota da Meta.** |
| b | **Consumo observado** (`requests_used` em `dados/stories.json`, 68 execuções) | por execução: média 12,2, mediana 8, máx. 52; por dia: ~22 (média observada hoje) | Medido. Fórmula: 2 + 2 × (stories ativos). Stories/dia: média 7,6 nos dias com story, máx. 25 |
| c | **Limites reais concedidos pela Meta** (uso do app / BUC) | **desconhecido** | O coletor **não grava** os cabeçalhos `X-App-Usage` / `X-Business-Use-Case-Usage`; logo **não há dado** para dizer que % do limite real é usado. Conferir no painel do aplicativo na Meta antes de aprovar |
| d | **Estimativas diárias** (extrapolação, rotuladas como estimativa) | ver tabela | Média/pior dia × nº de execuções |

| Cenário (estimativa) | Execuções/dia | Requisições/dia (média) | Requisições/dia (pior dia, 25 stories) |
|---|---|---|---|
| Observado hoje (~22% do previsto) | ~1,8 | ~22 | ~94 |
| Nominal atual (3 h) | 8 | ~140 | 416 |
| **Proposta (1 h)** | 24 | **~410** | **~1.250** |

- O produto 24 × 100 = 2.400 é só o **máximo teórico do teto interno**; não é cota da Meta nem parâmetro de aprovação (o avaliador deixou de normalizar por ele).
- O que os dados **permitem** avaliar: se alguma execução bateu o teto interno (`execucoes_no_orcamento`, hoje 0) e se houve erros da categoria `service` (HTTP 429/5xx e códigos 1, 2, 4, 17, 32, 613 — o único sinal indireto de limitação): **0 em 68 execuções**. O que **não** permitem: medir a folga frente ao limite real.
- Recomendação ao revisor: antes do merge, ler o uso do app no painel da Meta (e, se desejado, uma melhoria separada e pequena para registrar os cabeçalhos de uso — **não incluída aqui**, pois exige mexer no coletor). Se o limite real para esse app for inferior a ~1.250 chamadas/dia, reduzir a frequência (ex.: 2 h).
- Nenhum token ou credencial é lido, gravado ou exibido pelo avaliador.

## 3. GitHub Actions: limites e custo
- O repositório é **público**: minutos de runner padrão gratuitos. Se virasse privado: ~1 min cobrado por execução (22 s arredondados) → ~720 min/mês contra 2.000 gratuitos no plano Free.
- Uma execução dura mediana 22 s (máx. 50 s), `timeout-minutes: 15`.
- **Commits e Pages:** cada execução gera 1 commit do bot → **24 builds do Pages/dia** (hoje ≈ 2). O Pages tolera isso (limite flexível de 10 builds/hora); sem a retirada do gatilho do catálogo seriam ~48 builds/dia.
- **Agendador:** continua "melhor esforço". A mudança aumenta a probabilidade de execuções em horários favoráveis (cada slot descartado custa 1 h em vez de 3 h), mas **não garante regularidade**; por isso os critérios do §7.

## 4. Concorrência e idempotência
- Grupo `instagram-stories-<repo>` com `cancel-in-progress: false` serializa as execuções. Como cada execução dura ~22 s, só haveria fila se o agendador entregar várias execuções atrasadas juntas; o GitHub mantém **1 em execução + 1 pendente** por grupo, e a mais antiga pendente é cancelada ao chegar outra. Isso pode gerar execuções "canceladas" (benignas: o painel trata cancelamento como ≠ falha, e a próxima coleta cobre).
- O workflow já valida: exatamente **1 execução nova** por rodada, histórico anterior idêntico (prefixo), **no máximo 1 snapshot novo por story por execução**, metadados e fingerprint da conta preservados. Nada disso muda: aumentar a frequência só aumenta o número de rodadas, não altera a semântica (cada rodada acrescenta, nunca reescreve).
- Publicação: um único push comum, sem force; se o remoto mudou arquivos protegidos, bloqueia e preserva o inventário como artefato (7 dias). Mais rodadas ⇒ mais chances de corrida com outros commits do bot, mas a janela é de segundos e o rebase trata corridas em arquivos diferentes.
- Duplicidade: stories são chaveados por ID; um mesmo story nunca é duplicado, só ganha snapshots.

### 4a. Atualização do catálogo sem multiplicar commits e builds
Problema: sem `workflow_run`, uma coleta bem-sucedida pode aparecer atrasada no painel (o catálogo só seria regerado a cada 3 h, e o agendador do GitHub também descarta execuções). Com `workflow_run` puro, cada coleta horária geraria um commit + build do Pages (24/dia a mais).

Alternativa adotada: **manter o gatilho e decidir a publicação** (`scripts/decidir_publicacao_catalogo.py`, passo entre "Gerar catálogo" e "Publicar"). Se a decisão for "não publicar", o arquivo local é revertido, o `git diff` fica vazio e **não há commit nem build**.
| Situação (evento `workflow_run` de stories) | Decisão |
|---|---|
| conclusão ≠ success (falha, cancelamento, timeout) | publica **na hora** |
| mudança de estado/ocorrências do workflow, ou recuperação após não-sucesso | publica na hora |
| **resultado efetivo da coleta** em `dados/stories.json` (`status`, `listing_status`, `pagination_status`, `insights_status`): coleta não saudável (parcial/falha) ou qualquer mudança nesses campos (complete→partial, complete→failed, partial/failed→complete, listagem, paginação, insights), **mesmo com o workflow em `success`** | publica **na hora**; coleta não saudável nunca é adiada |
| mudança de integridade do arquivo (`json_valido`/`estrutura`) | publica na hora |
| mudança em qualquer outra fonte do catálogo | publica |
| sucesso de rotina **saudável, sem mudança relevante de estado**, e catálogo anterior com < 2 h | **coalesce** (sem commit) |
| sucesso de rotina e catálogo anterior com ≥ 2 h | publica |
| outros eventos (agenda do catálogo, push, outras coletas) | comportamento anterior |
Efeito: no máximo ~12 commits/dia de catálogo por causa de stories (contra 24); a evidência de stories no painel envelhece no máximo ~2 h (+ intervalo da coleta de 1 h = ~3 h) frente ao limite de 6 h do painel — um sucesso não aparece atrasado; falhas nunca são retardadas (não prejudica a identificação de falhas). O gerador do catálogo passou a registrar também `pagination_status` em `coleta` (campo extra, sem efeito na classificação do painel). Os testes cobrem cada linha da tabela, inclusive as transições complete→partial, complete→failed e partial→complete com workflow `success`. Alternativa descartada: consulta direta do painel à API do GitHub (60 req/h sem autenticação e dependência nova no cliente).

## 5. Crescimento dos dados (ponto de atenção)
`dados/stories.json` tem 444 KB (219 stories, 387 snapshots de ~547 B, 68 execuções de ~478 B). Com observação horária, um story ativo por até 24 h acumula até ~24 snapshots (hoje 1,8 em média):
- ~7,6 stories/dia × 24 × 547 B ≈ **100 KB/dia** + execuções 24 × 478 B ≈ 11 KB/dia → **~3,3 MB/mês** no arquivo (≈ 40 MB/ano) e um commit por hora com esse arquivo, o que aumenta o histórico Git.
- O painel e o compilador leem o arquivo inteiro a cada uso; milhares de snapshots por story **não** são usados (só o último valor confirmado de views/reach).
- Mitigações **futuras, fora desta proposta** (exigem mexer no coletor): gravar snapshot só quando a métrica muda, ou arquivar snapshots antigos em um arquivo separado. Reavaliar após os 7 dias; se o crescimento passar de ~150 KB/dia, voltar a 2 h.

## 6. Conciliação por ID entre Meta e Metricool
Dados reais atuais (conferidos por `tests/test_stories_cadencia.py`):
- Meta 219, Metricool 215, **em comum 212**, só Meta 7 (11–13/11, anteriores à cobertura do Metricool), só Metricool 3 (16/11, 27/11, 03/12), **união 222** IDs distintos.
- **O painel já contabiliza corretamente.** `scripts/stories_snapshot.py` monta um dicionário por ID: cada story vira **um** registro; a contagem do trimestre é de registros únicos (222). O Supabase hoje guarda 219 porque a última sincronização (17/12 11:43 UTC) é anterior às coletas do dia 18; a próxima sincronização o levará a 222.
- **Regras de precedência (não há soma entre fontes):**
  1. Identidade e contagem: ID do story.
  2. Data e hora de publicação: **Meta** (autoridade). Para stories só no Metricool, a data vem do horário do Metricool convertido para BRT e é marcada `date_estimated_from_metricool`. Nos 212 IDs comuns, a data BRT coincide em 100% e o horário difere no máximo ~1 h.
  3. Métricas: campos **distintos por fonte**: Meta → `views`, `reach` (último valor confirmado); Metricool → `impressions`, `organic_reach`, `replies`, `exits`/`taps_back`/`taps_forward`. Nunca se somam nem se sobrescrevem; nos comuns `views` ≠ `impressions` (nenhum igual: são medições diferentes em momentos diferentes), por isso ficam lado a lado.
  4. Métrica ausente = `n/d` (null), nunca zero. Stories só no Metricool não têm `views`/`reach`: ficam n/d no painel e contam apenas na quantidade.
  5. Registros duplicados de ID dentro de uma mesma fonte são recusados (`Business ID inválido/repetido`).
- **Limites:** `views` do painel cobre só stories com inventário Meta (219 de 222); "cobertura dos valores (N de M)" já exibe essa lacuna. Os 3 só-Metricool têm 13–16 impressões (baixíssimo alcance).
- **Sem reescrita histórica:** nada na proposta altera registros existentes.

## 7. Monitoramento por 7 dias (experimento controlado) e critérios objetivos
Usar `scripts/avaliar_cadencia_stories.py --inicio <data do merge> --inventario-anterior <cópia de dados/stories.json do dia 0>` (somente leitura; `GITHUB_TOKEN` de leitura opcional) uma vez ao dia e no 7º dia. Marcos: D0 (cópia do inventário e baseline), D1, D3, D7.

**Definições.** *Coleta válida* = execução `success` do GitHub **pareada** com uma execução `complete` no inventário (pareamento por horário de início). Execuções canceladas, interrompidas, com falha, `success` sem publicação no inventário e coletas parciais **não** são coletas válidas. Medidas separadas: **previstas** (24/dia); **iniciadas** (agendadas e manuais); **concluídas com sucesso** (GitHub); **coletas completas vinculadas a execução agendada**; **coletas completas manuais vinculadas**; **coletas completas só no inventário** (sem execução correspondente comprovada); **parciais**; **falhas e cancelamentos**. *Cobertura de agendamento* = execuções agendadas iniciadas ÷ previstas (o que o GitHub entregou). *Sucesso do agendamento automático* = horas previstas com coleta completa **vinculada a execução agendada** ÷ previstas — registros sem correspondência comprovada e coletas manuais **nunca** entram nele. *Disponibilidade efetiva dos dados* (`cobertura_efetiva`) = horas previstas com ao menos uma coleta completa de qualquer origem ÷ previstas (o que o painel recebeu); é medida à parte. Intervalos sem coleta válida são medidos **incluindo as bordas**: início da janela → 1ª coleta válida, entre coletas válidas, última válida → fim da janela; janela sem execuções = um único intervalo do tamanho da janela; com uma única execução = dois intervalos de borda.

**Relatório (gerado pelo avaliador):** execuções previstas, iniciadas, bem-sucedidas, efetivamente publicadas (válidas), parciais, concluídas sem publicação, falhas, cancelamentos/interrompidas; maior intervalo sem coleta válida; cobertura efetiva e de agendamento; consumo da API (observado por execução e por dia; orçamento interno; uso dos limites reais da Meta = indisponível); crescimento de `stories.json` (bytes antes/depois e KB/dia); novos IDs exclusivos da Meta e exclusivos do Metricool; preservação integral do histórico anterior; veredito.

| Critério | Regra | Decisivo | Baseline 3 h (12/11–18/12) |
|---|---|---|---|
| Disponibilidade **efetiva** dos dados | ≥ 70% | sim | ~22% |
| Sucesso do agendamento automático (só coletas vinculadas) | ≥ 70% | informativo | 22% |
| Cobertura de agendamento | ≥ 70% | informativo | 22% |
| Maior intervalo sem coleta válida | ≤ 6 h | sim | 28,9 h |
| Intervalos sem coleta válida > 12 h / > 24 h | 0 / 0 | sim | 37 / 3 |
| Intervalo p95 | ≤ 3 h | informativo | 23,5 h |
| Falhas de execução | 0 | sim | 0 |
| Cancelamentos/interrompidas | ≤ 3 | informativo | 0 |
| `success` sem publicação válida | 0 | sim | 0 |
| Coletas parciais ÷ publicadas | ≤ 10% | informativo | 5,9% |
| Erros Graph categoria `service` | 0 | sim | 0 |
| Execuções que bateram o orçamento **interno** | 0 | sim | 0 |
| Atraso p90 publicação → 1ª observação | ≤ 6 h | informativo | 15,2 h |
| Maior atraso até a 1ª observação | ≤ 12 h (duro < 24 h) | sim | 19,4 h |
| Metricool ausentes do inventário Meta | ≤ 1,4% | informativo | 1,4% |
| Crescimento de `stories.json` | ≤ 150 KB/dia | informativo | ~0 |
| Histórico preservado / snapshots por story por execução | verdadeiro / ≤ 1 | sim | n/a / 1 |

**Aprovar:** todos os critérios decisivos atendidos nos 7 dias corridos.
**Ajustar** (ex.: cron de 2 h): cobertura efetiva entre 50% e 70%, crescimento de `stories.json` acima de ~150 KB/dia ou um intervalo isolado > 12 h.
**Reverter** (voltar o cron para `17 0,3,6,9,12,15,18,21 * * *`): ≥ 2 falhas em 24 h; qualquer intervalo sem coleta válida > 24 h; histórico não preservado; mais de 1 snapshot por story por execução; erros `service` em 2 execuções seguidas; ou aviso de limite da Meta.

## 7a. Proposta (não implementada): monitorar o uso real da Graph API
Mantém-se a distinção: o teto interno (100/execução) não é a cota da Meta. A Meta devolve o uso do app e da conta de negócio nos cabeçalhos de resposta `X-App-Usage` (percentuais `call_count`, `total_cputime`, `total_time`) e `X-Business-Use-Case-Usage` (por ID de conta: `type`, `call_count`, `total_cputime`, `total_time`, `estimated_time_to_regain_access`), **quando a Meta os disponibiliza** (podem faltar em algumas respostas).
Proposta para uma etapa futura **separada e autorizada** (nesta etapa o coletor não é alterado):
1. Em cada resposta, ler só esses dois cabeçalhos e guardar, **por execução**, o **máximo** de cada percentual e `estimated_time_to_regain_access` (ex.: campo `meta_usage` em `runs[-1]`: `{app_call_count_max, app_cputime_max, app_time_max, buc_call_count_max, buc_cputime_max, buc_time_max, regain_access_max_min, observado: true|false}`).
2. **Não gravar** URL com token, demais cabeçalhos, corpo da resposta, IDs de conta (guardar no máximo o tipo do uso), nem qualquer credencial; os valores são números percentuais anônimos. Cabeçalho ausente = `observado: false` (n/d, nunca zero).
3. Sem nova chamada à API (leitura dos cabeçalhos das chamadas já feitas) e sem mudar a lógica de coleta/validação; o campo é aditivo e compatível com a verificação de "prefixo idêntico".
4. Avaliador: passa a reportar p95/máximo dos percentuais e a aplicar limites objetivos — aprovação: máximo < 50%; ajuste (cron de 2 h): 50–80%; reversão: ≥ 80% ou `estimated_time_to_regain_access` > 0 ou erros `service`.
5. Enquanto isso não existe, a verificação manual é no painel do app na Meta (uso de chamadas) antes do merge e no 7º dia.

## 7b. Evidência do ciclo automático do catálogo (E6)
A revisão independente confirmou a atualização automática do catálogo e a correspondência entre o site publicado e a `main`: commit **`1f0a5fa`** ("chore: atualiza catalogo de fontes", `github-actions[bot]`, 2026-12-18 17:46 UTC), catálogo com `gerado_em` = `2026-12-18T17:46:30Z`, idêntico ao servido pelo GitHub Pages (conferido de novo nesta etapa). Isso valida o ciclo coleta → catálogo → commit na `main` → Pages com o esquema novo da E6.

## 8. Riscos e pendências para decisão
1. Limites reais da Graph API concedidos à Meta para o app: **não mensuráveis com os dados atuais** (verificar no painel da Meta).
2. O agendador do GitHub continua sem garantia; a melhora é probabilística. Se a cobertura ficar < 40%, a alternativa (fora do escopo autorizado) seria um disparador externo.
3. Crescimento do arquivo e do histórico Git (ver §5).
4. A mudança só entra em vigor após o merge (e o cron lê o workflow da branch padrão).
