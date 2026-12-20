# Coletor de contas Meta: completude, referência temporal e reversão

Documento técnico dos PRs #64 (esquema tolerante), #62 (coletor corrigido) e #63 (Status). Sem alteração de dados reais.

## Campos gravados (opcionais, validados em `scripts/account_schema.py`)

- `networks.<rede>.coverage`: um estado por item esperado (seguidores e cada Insight). `ok` coincide sempre com um valor
  gravado; qualquer outro estado traz um motivo de código fixo. Não existe ausência sem explicação. Se a rede não trouxe
  nenhum valor, `coverage.network` registra o diagnóstico da rede.
- Estados: `ok`, `no_data_available`, `unsupported_metric`, `insufficient_permission`, `request_error`, `validation_error`,
  `communication_failure`, `account_unavailable` (conta Instagram não vinculada ou ID inválido) e `not_executed`
  (consulta não feita, por exemplo sem ID da conta ou por orçamento).
- `collection`: resumo derivado dos valores gravados (`complete`, `partial`, `no_data_available`), recalculado pelo validador.
- `reference`: `facebook` usa o `end_time` nativo de cada bucket; `instagram` registra a janela solicitada
  (`requested_window_unconfirmed`), porque a resposta de `total_value` não informa a janela que cobre.

## Referência temporal

| Conceito | Onde fica |
|---|---|
| Data da coleta | `captured_at` e `date` da observação |
| Janela efetiva da métrica | Facebook: `end_time` do bucket; Instagram: `reference.instagram_window` (solicitada) |
| Período solicitado | `requested_since` e `requested_until` (Facebook); um dia civil fechado em BRT (Instagram) |
| Último valor válido | `coverage.<métrica>.last_valid` (valor, `end_time`, `lag_days`), só em itens não `ok` |
| Defasagem | `lag_days` ≥ 1 |

Só o bucket do período solicitado (que termina na data `requested_until` e já está fechado) vira valor corrente. Um bucket
anterior com valor válido nunca entra em `insights`: fica como `last_valid` de um item `no_data_available`
(`requested_period_missing` ou `latest_bucket_null`). A coleta não é `complete` com referências temporais incompatíveis.

### Janela do Instagram

A documentação da Meta descreve `since` e `until` como timestamps de um intervalo **inclusivo**. Duas datas (D-1 e D) podem,
portanto, abranger dois dias, com o dia corrente ainda aberto. O coletor passa a pedir um dia civil BRT fechado
(`00:00:00` a `23:59:59` de D-1) em Unix timestamps. A resposta não confirma a janela; a conferência é feita na primeira
coleta real comparando com a série diária independente do Metricool para o mesmo dia (mesma origem Meta, portanto
verificação de consistência, não confirmação independente). Enquanto isso o estado de referência permanece
`requested_window_unconfirmed`.

## Erros da Graph API

Códigos documentados: 190/102 (token/sessão) e 10/200-299 (permissões) → `insufficient_permission`; 1, 2, 4, 17, 32, 341, 613
e 800xx (transitórios ou limites) e HTTP 429/5xx → `communication_failure`. Código 100 e HTTP 400 → `request_error` (requisição
rejeitada, causa não atribuída), com o subcódigo numérico quando houver (`meta_100_sub_N`). Só vira `unsupported_metric` quando a
mensagem do erro diz que a métrica de Insights é inválida; a mensagem é comparada, nunca gravada.

## Mais de uma tentativa no mesmo dia

Hoje há **uma observação por dia** e o coletor não faz requisições quando já existe a do dia. Proposta (não implementada, exige
alteração estrutural e aprovação): lista aditiva `supplements` dentro da observação, onde cada tentativa posterior guarda
`captured_at` próprio e só os itens que estavam ausentes. Regras: nunca alterar o registro original nem valores já gravados;
suplemento nunca substitui valor por ausência; consolidações usam um único valor por métrica e dia (o original, ou o suplemento
quando o original não tem o item); consumidores atuais, que leem apenas os campos existentes, não mudam.
Alternativa mínima adotada: uma observação por dia e a primeira coleta real planejada para um dia ainda sem registro.

## Reversão

Um `git revert` do #62 isolado, **sem** o #64, faria o validador anterior rejeitar o histórico ampliado (`observation_keys`).
Por isso o #64 entra primeiro: o validador tolerante permanece e reverter só o #62 devolve o coletor antigo, que continua
gravando no histórico ampliado (teste de recuperação em `tests/test_account_schema.py` e simulação de ponta a ponta registrada no PR).
Nenhuma observação é apagada, editada ou removida.
