# Redução de permissões de escrita nos workflows (Fase 0, item 0.4)

Escopo: `update-account-observations.yml` e `catalogo.yml`. Nenhuma credencial, ruleset, Environment, automação externa,
Supabase, backup, painel ou sincronização foi alterado. Frequência e orçamento de requisições à Meta não mudaram.

## Antes × depois (permissões efetivas)

| Workflow | Job | Antes | Depois |
|---|---|---|---|
| Observações de conta Meta | único (`observe`): coletava com segredos da Meta **e** publicava | `contents: write` no workflow; segredos Meta e escrita no mesmo job | — |
| | `coletar` | — | `contents: read`; segredos Meta; **sem escrita**, sem `GITHUB_TOKEN` de escrita; só entrega `candidate.json` (artefato, 1 dia) |
| | `publicar` | — | `contents: write`; **sem segredos Meta**; recebe só o artefato, revalida e publica só `dados/contas.json` |
| Catálogo de fontes | único (`catalogo`): gerava e publicava | `contents: write` + `actions: read` no workflow | — |
| | `gerar` | — | `contents: read` + `actions: read`; sem escrita; entrega só `catalogo.json` |
| | `publicar` | — | `contents: write`; não executa o gerador nem lê execuções; valida o artefato e publica só `historico/data/catalogo.json` |

Ambos agora têm `permissions: {}` no nível do workflow e `persist-credentials: false` em todos os checkouts; a credencial de
escrita existe apenas no push do job publicador (variável de ambiente do processo git, não gravada no `.git/config`).

## Controles preservados
- Guardas de escopo: o commit só toca `dados/contas.json` (índice temporário + `commit_scope`) / só `catalogo.json`.
- Proteção contra sobrescrita: histórico anterior preservado como prefixo, no máximo uma observação nova, data == hoje (BRT),
  `remote_account_changed`, árvore limpa.
- Concorrência (`account-observation`, `catalogo`; `cancel-in-progress: false`), gatilhos, cron e testes offline.
- Uma observação por dia: se já existe observação do dia, `collect` não faz requisições, não gera candidato e `publicar` nem executa.

## Arquivos intermediários e divulgação pública
- Conteúdo: `candidate.json` é o próprio `dados/contas.json` acrescido de uma observação, e `catalogo.json` é o próprio
  `historico/data/catalogo.json`. Ambos já são publicados no repositório público (e no Pages); o artefato não carrega nada além disso.
  Só um arquivo é enviado (nada de `.git`, ambiente, logs ou segredos); retenção de **1 dia**. Em repositório público os artefatos
  podem ser baixados por qualquer usuário autenticado do GitHub, por isso a validação abaixo é obrigatória nos dois lados.
- `account_observations.py inspect` (na coleta e de novo na publicação): só `candidate.json`, esquema válido, sem URLs,
  `access_token`, `Bearer`, tokens `EAA…`/`ghp_`, textos longos nem o valor do segredo da Meta; mensagens de erro sem conteúdo.
- `catalogo_artefato.py validar`: exige as 8 chaves do catálogo (e nenhuma extra), `schema_version == 1`, fuso, `gerado_em`
  em UTC, lista de arquivos com tipos e campos por item, caminhos únicos e sem `..`, os quatro arquivos essenciais de `dados/`,
  cobertura com linhas/células/estados e blocos externos íntegros. **Indisponibilidade legítima de fonte externa é aceita**
  (`execucoes`/`supabase` com `disponivel: false` e `motivo` como `api_indisponivel`, `sem_credencial_de_leitura`,
  `configuracao_ausente`, `supabase_indisponivel`), mas só quando identificada; "indisponível sem motivo" ou "disponível com
  motivo" é recusado. `{"schema_version": 1}` e `{"schema_version": 1, "arquivos": false}` agora são recusados (regressão).

## Corrida na publicação do catálogo
O publicador não usa mais `pull --rebase`. A cada tentativa: busca a main, `reset --hard` nela, valida o artefato **contra o
catálogo que a main já tem** e contra o **inventário da main**, e só então commita e faz push fast-forward. Se `gerado_em` do
artefato for anterior ao da main, ou o artefato tiver menos da metade dos arquivos, ele é recusado. Se a main avança entre a
busca e o push, o push é rejeitado e a tentativa seguinte revalida tudo.

## Código de saída do publicador (sem falha silenciosa)
O passo de publicação roda com `shell: bash` (`-eo pipefail`) e `set -euo pipefail`, **sem pipe nem `tee`**: o código de saída do
Python é o do passo. O resultado vai para `GITHUB_OUTPUT` (`resultado=publicado|inalterado|obsoleto`) e a conferência do Pages
só roda com `resultado == 'publicado'`.

| Situação | Job | Registro |
|---|---|---|
| Falha de validação (esquema, conteúdo, arquivos extras) | **falha** | `artefato rejeitado (…)` |
| Artefato truncado (menos da metade dos arquivos) ou inventário incompatível | **falha** | código `artefato_truncado`/`inventario_*` |
| Falha definitiva de push (4 tentativas) | **falha** | `sem_publicacao` |
| Artefato comprovadamente mais antigo que o catálogo da main | sucesso, sem publicar | `artefato descartado (artefato_obsoleto)`; `resultado=obsoleto` |
| Catálogo idêntico ao da main | sucesso, sem publicar | `resultado=inalterado` |
| Publicado | sucesso | `resultado=publicado` → Pages é conferido |

## Inventário do catálogo contra a main
O job `gerar` registra o commit da main em que o catálogo foi gerado (`base`, saída do job; não é segredo). O publicador compara o
catálogo com os `*.json` de `historico/data/` e `dados/` (mesma regra do gerador, exceto `catalogo.json`) em `base` e na main atual:

| Caso | Tratamento |
|---|---|
| Arquivo existe na main (em `base` e agora) e **não está** no catálogo | **bloqueia** (`inventario_omitido`) — nunca se publica catálogo que omita arquivo existente, mesmo perda de um só |
| Catálogo lista arquivo que não existia em `base` | **bloqueia** (`inventario_fantasma`) |
| Arquivo existe, mas a entrada diverge do conteúdo real em `base` (bytes ou `json_valido`; ex.: arquivo inválido declarado válido) | **bloqueia** (`inventario_divergente`) |
| Arquivo existente e realmente inválido/incompleto, descrito como `json_valido: false` | **aceito** (é a informação correta) |
| Arquivo **novo** entrou na main depois da geração | tolerado, registrado (`novos_apos_geracao`); entra na próxima geração |
| Arquivo **removido legitimamente** depois da geração | tolerado, registrado (`removidos_apos_geracao`) |
| Arquivo removido **antes** da geração | não consta de `base`: nunca bloqueia |
| Supabase/GitHub indisponíveis | aceito, desde que identificado (`disponivel: false` + `motivo`); independe do inventário |

`gerar` aplica a mesma verificação antes de enviar o artefato (contra o próprio checkout), então a omissão é detectada nos dois jobs.

**Evidência desatualizada (mesmo tamanho em bytes).** Verificado: na versão `8672d82` uma alteração de conteúdo de mesmo tamanho
em arquivo listado, feita na main entre a geração e a publicação, passava (a checagem só comparava com o commit de geração) e o
catálogo publicava metadados antigos como atuais. Corrigido: o publicador compara o **sha do blob** de cada arquivo listado entre
`base` e a main atual; qualquer diferença (mesmo tamanho ou não) descarta o artefato como `evidencia_desatualizada`
(`resultado=obsoleto`, job com sucesso, motivo no log), e a geração seguinte — disparada pela própria mudança via `workflow_run`/push
ou pelo cron de 3 h — publica o catálogo correto. Teste de regressão cobre mudança de mesmo tamanho e de tamanho diferente.

**Procedimento de recuperação.** O bloqueio por inventário nunca é permanente, pois compara com a main *no momento*: (1) abrir o
log do job `publicar` e ler o código e os caminhos; (2) reexecutar o workflow (`workflow_dispatch`) — o `gerar` regenera o catálogo
a partir da main atual, que já reflete remoções e adições; (3) se `inventario_omitido` persistir após regenerar, é defeito do
gerador (`gerar_catalogo.py`), não da main: o painel segue usando o catálogo anterior, que permanece intacto na main; (4) nenhuma
etapa exige editar o catálogo à mão.

## Crescimento do histórico de contas
Com observação completa simulada (14 métricas, cobertura, coleta e referência) cada dia acrescenta **≈ 1,77 KB** a
`dados/contas.json` (≈ 0,63 MB por ano). O limite inicial de 262.144 bytes seria atingido em **≈ 148 dias** (por volta de
maio de 2027) e bloquearia a publicação; com observações o dobro maiores, em ≈ 74 dias. Mudanças:
- teto absoluto de `candidate.json` passa a 2 MiB (≈ 3,2 anos ao ritmo simulado; ≈ 1,6 ano se as observações forem 2× maiores);
- novo limite **relativo**: o candidato não pode ser mais que 16 KiB maior que o `contas.json` atual (uma observação nunca chega
  perto disso), o que continua barrando arquivos excessivos mesmo com o teto maior;
- aviso na saída quando o arquivo chega a 50% do teto (≈ 1,5 ano), para planejar com antecedência.
Solução sustentável (**proposta, não implementada**, exige autorização por mexer no formato lido pelo painel): quando o aviso
aparecer, arquivar anos fechados em `dados/contas-AAAA.json` (imutáveis, copiados sem alteração) mantendo em `contas.json` a
janela recente e um índice dos arquivos; nada é apagado e o histórico completo segue verificável. Até lá o teto atual dá folga.

## Recuperação de falha do publicador (limites reais)
Decisão do responsável: a publicação no mesmo dia continua exigida e não há recuperação retroativa automática. Teto de 2 MiB e aviso em 50% aprovados provisoriamente; a divisão por ano não foi implementada. A regra "data da observação == hoje em Brasília" foi mantida. Comportamento demonstrado em teste:
- coleta às 10h47 e publicação refeita **no mesmo dia** (até 23h59 BRT): funciona, sem nova requisição à Meta;
- publicação refeita **no dia seguinte**: recusada (`current_observation`), nada é enviado, histórico intacto;
- se a coleta do dia seguinte já foi publicada, a observação atrasada é recusada (`account_history_changed`): nunca entra fora
  de ordem, nunca duplica nem sobrescreve.
Portanto a recuperação pelo artefato vale **apenas até o fim do dia da coleta** (≈ 13 h após o cron), e não pelos 3 dias que
eu havia indicado; a retenção do artefato foi reduzida para 1 dia por higiene. Se o publicador falhar e ninguém reexecutar no
mesmo dia, aquele dia fica sem observação (ausência ≠ zero; sem backfill). Uma tolerância de 1 dia (aceitar `date == ontem`
quando for estritamente posterior à última observação) seria possível, mas relaxaria um guarda existente e fica para decisão sua.

## Reversão
Reverter o commit de merge deste PR restaura os workflows de job único. Não há dados, esquemas ou segredos a desfazer.

## Gatilhos decorrentes do merge
- `update-account-observations.yml`, `scripts/account_observations.py` e `tests/…` estão nos caminhos de push do próprio workflow:
  **o merge dispara uma execução**. Se a observação do dia já existir, é skip sem requisições; se não, coleta real (14 requisições).
  Recomenda-se mesclar depois da observação do dia (após ~10h47 BRT) e fora do congelamento de 31/12 a 07/01.
- `catalogo.yml` não está nos seus próprios caminhos de push e `gerar_catalogo.py` não foi alterado: o merge não o dispara
  diretamente (próxima execução: cron, ou `workflow_run` das coletas).
- Commits do publicador usam `GITHUB_TOKEN` e não disparam outros workflows; o Pages é reconstruído normalmente.
