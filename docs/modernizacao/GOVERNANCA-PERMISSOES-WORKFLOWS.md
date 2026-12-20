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
catálogo que a main já tem** e só então commita e faz push fast-forward. Se `gerado_em` do artefato for anterior ao da main,
ou o artefato tiver menos da metade dos arquivos do catálogo atual, ele é descartado (obsoleto: job termina sem alterar nada;
truncado: job falha). Se a main avança entre a busca e o push (outro arquivo ou catálogo mais novo), o push é rejeitado e a
tentativa seguinte revalida. Testes com remoto bare local cobrem: avanço sem relação, catálogo mais novo, corrida no push,
catálogo idêntico e truncado.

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
A regra "data da observação == hoje em Brasília" foi mantida. Comportamento demonstrado em teste:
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
