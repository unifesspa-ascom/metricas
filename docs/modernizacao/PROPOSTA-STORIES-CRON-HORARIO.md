# Proposta — coleta de stories do Instagram a cada hora (para revisão; não publicada)

Branch exclusiva `claude/stories-cron-horario`. Nenhuma mudança no coletor (`scripts/update_stories.py`), nas validações do workflow, nos dados, nos limites do painel (6 h / 12 h) nem na metodologia do RGI. Sem agendador externo e sem Supabase Cron.

## 1. O que a proposta muda
| Arquivo | Mudança |
|---|---|
| `.github/workflows/update-stories.yml` | somente o cron: `17 0,3,6,9,12,15,18,21 * * *` → **`17 * * * *`** (24 execuções/dia, minuto 17, longe do início da hora) + comentário |
| `.github/workflows/catalogo.yml` | retira "Observar stories do Instagram" dos gatilhos `workflow_run` (o catálogo continua regerado a cada 3 h e por outras coletas) — evita dobrar commits e builds do Pages |
| `historico/interface/status-config.json` | `agendamento_por_dia` 8→24 e textos "a cada hora" (só para a nota de cadência; os limites 6 h/12 h não mudam) |
| `scripts/avaliar_cadencia_stories.py` + testes | avaliador somente-leitura dos critérios (§7) |

## 2. Consumo da Graph API (estimativa)
Medido em 68 execuções reais: requisições por execução = **2 + 2 × (stories ativos observados)**, com mediana 8, média 12,2, máximo 52, orçamento por execução 100 (`REQUEST_BUDGET`, `PAGE_BUDGET=5`). Stories publicados por dia: média 7,6 nos dias com story, máximo 25.

| Cenário | Execuções/dia | Requisições/dia (média) | Requisições/dia (pior dia, 25 stories) |
|---|---|---|---|
| Observado hoje (~22% do previsto) | ~1,8 | ~22 | ~94 |
| Nominal atual (3 h) | 8 | ~140 | 416 |
| **Proposta (1 h)** | 24 | **~410** | **~1.250** |
Teto absoluto: 24 × 100 = 2.400/dia. O pior caso estimado é ~3× o nominal atual. **Não verifiquei a cota efetiva do aplicativo na Meta**: conferir no painel do aplicativo (uso de chamadas/BUC) antes de aprovar; se o limite diário para essa conta for inferior a ~1.250 chamadas, reduzir a frequência (ex.: a cada 2 h). O coletor já interrompe ao atingir o orçamento (`execucoes_no_orcamento` é critério de reversão).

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

## 7. Monitoramento por 7 dias e critérios objetivos
Usar `scripts/avaliar_cadencia_stories.py --inicio <data da mudança> --inventario-anterior <cópia de dados/stories.json do dia 0>` (somente leitura; `GITHUB_TOKEN` de leitura opcional) uma vez ao dia, e no 7º dia para a decisão. Marcos: D0 (cópia do inventário e baseline), D1, D3, D7.

| Critério | Regra de aprovação | Baseline 3 h (12/11–18/12) |
|---|---|---|
| Cobertura: execuções agendadas concluídas / previstas (24/dia) | ≥ 70% | 22% |
| Maior intervalo entre execuções | ≤ 6 h | 28,9 h |
| Intervalo p95 | ≤ 3 h | 23,5 h |
| Intervalos > 12 h / > 24 h | 0 / 0 | 37 / 3 |
| Falhas de execução | 0 | 0 |
| Atraso p90 publicação → 1ª observação | ≤ 6 h | 15,2 h |
| Maior atraso até a 1ª observação | ≤ 12 h (duro: < 24 h) | 19,4 h |
| Stories do Metricool ausentes do inventário Meta | ≤ 1,4% e nenhum atribuível a lacuna | 1,4% (3/215) |
| Requisições/dia (p95) ÷ orçamento diário (2.400) | ≤ 50% | 2,4% |
| Execuções que bateram o orçamento por execução | 0 | 0 |
| Histórico preservado (runs/snapshots anteriores idênticos) | verdadeiro | n/a |
| Snapshots por story por execução | ≤ 1 | 1 |
Acompanhamento adicional (informativo): cancelamentos (esperados em pequeno número), crescimento de `stories.json` (KB/dia), builds do Pages/dia, quantidade de alertas do painel (stories Meta deve sair de "atraso").
**Aprovar:** todos os critérios atendidos no 7º dia. **Reverter** (voltar o cron para 3 h) se: ≥ 2 falhas em 24 h, qualquer intervalo > 24 h, histórico não preservado ou consumo p95 > 80% do orçamento. **Ajustar** (ex.: 2 h) se a cobertura ficar entre 40% e 70% ou o crescimento do arquivo passar de ~150 KB/dia.

## 8. Riscos e pendências para decisão
1. Cota real da Graph API (verificar no painel da Meta).
2. O agendador do GitHub continua sem garantia; a melhora é probabilística. Se a cobertura ficar < 40%, a alternativa (fora do escopo autorizado) seria um disparador externo.
3. Crescimento do arquivo e do histórico Git (ver §5).
4. A mudança só entra em vigor após o merge (e o cron lê o workflow da branch padrão).
