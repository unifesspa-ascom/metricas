# Monitoramento do consumo da Graph API (etapa intermediária)

Estado: implementado na branch `claude/graph-api-monitoramento`, **aguardando revisão**. Não ativa a coleta horária, não altera o PR #44, não avança para a E3.

## 1. Contexto
O painel Meta for Developers mostra o **volume de chamadas por permissão** em 30 dias (`pages_show_list` 7.700, `pages_read_engagement` 7.700, `business_management` 7.400, `read_insights` 816), mas não o percentual de uso dos limites efetivos. Esses volumes **não são somados nem são cota**. Os percentuais de uso só vêm nos cabeçalhos das respostas da API: `X-App-Usage`, `X-Business-Use-Case-Usage` e `X-Page-Usage` (quando a Meta os envia). Esta etapa passa a registrá-los, de forma agregada e segura.

## 2. O que muda
| Arquivo | Mudança |
|---|---|
| `scripts/graph_usage.py` (novo) | agregador puro dos três cabeçalhos; nunca levanta exceção; sem I/O |
| `scripts/update_stories.py` | `Client.get` entrega os cabeçalhos da resposta **já obtida** ao agregador; `collect` grava `runs[-1].meta_usage`. Frequência (3 h), orçamento (100 req/execução, 5 páginas), validações e fluxo de coleta **inalterados**; nenhuma requisição adicional |
| `scripts/gerar_catalogo.py` | `resumo_uso_api()` agrega as últimas 24 h de `meta_usage` e grava `uso_api` **somente** na entrada de `dados/stories.json` do catálogo |
| `historico/interface/status.js`, `status.css`, `status-config.json` | seção compacta "Consumo observado da API (Graph)" com os limites internos 50%/80%; novo token de cache `e6-uso-api` em `status.html`, `index.html`, `rgi.html` |
| testes | `tests/test_graph_usage.py` (24), `tests/test_status_uso_api.cjs` (9), 2 testes de navegador; ajuste intencional do teste de token de cache |
| `tests/browser/{navegacao,status}.browser.cjs` | as mesmas correções de estabilidade já presentes no PR #44 (espera efetiva do `aria-selected`; contador do catálogo corrompido relativo a uma referência, sem depender da quantidade de alertas reais). Hunks idênticos aos do PR #44: sem conflito entre os dois |

Não alterados: workflow `update-stories.yml`, dados históricos, fórmulas, RGI, Supabase, automação externa, frequência e limites 6 h/12 h do painel.

## 3. Estrutura dos dados agregados (`runs[-1].meta_usage`, esquema 1)
```json
{
  "schema": 1,
  "observado_em": "2026-12-19T10:00:03+00:00",      // hora da última resposta com cabeçalho; null se nenhuma
  "respostas": 14,                                   // respostas HTTP recebidas na execução
  "respostas_com_cabecalho": 14,                     // respostas com ao menos um cabeçalho de uso legível
  "respostas_ilegiveis": 0,                          // cabeçalho presente mas inválido (JSON/estrutura)
  "app":  {"respostas": 14, "call_count_max": 12, "total_cputime_max": 3, "total_time_max": 4},   // ou null
  "page": null,                                      // X-Page-Usage ausente = N/D
  "business_use_case": {                             // ou null
    "respostas": 14,
    "tipos": {"instagram": {"respostas": 14, "call_count_max": 20, "total_cputime_max": 9, "total_time_max": 8, "tempo_recuperacao_max_min": 0}}
  }
}
```
- Cada categoria de limite (aplicativo, página, caso de uso de negócio **por tipo**) é preservada separadamente; nada é somado.
- Máximo por execução de cada percentual; `0` legítimo permanece `0`; **ausente/ilegível = `null` (N/D), nunca zero**; `tempo_recuperacao_max_min` só quando informado.
- No catálogo (`dados/stories.json` → `uso_api`): `{janela_horas: 24, execucoes_janela, execucoes_com_medicao, ultima_medicao, categorias: {app, page, business_use_case: {<tipo>: {...}}}}`.

## 4. Segurança
Nunca gravados: tokens, credenciais, URLs, cabeçalhos completos, IDs de aplicativo/conta/página/empresa (as chaves do `X-Business-Use-Case-Usage`, que são IDs, são **descartadas**), corpos de resposta. O `type` do caso de uso só é guardado se casar `^[a-z][a-z0-9_]{0,39}$` (senão `"outro"`), com no máximo 20 tipos. Valores numéricos precisam ser finitos, ≥ 0 e ≤ 10.000. Os logs do coletor não ganharam nenhuma linha nova.

**Verificação final (revisão do PR #45).** O caminho completo cabeçalho → `meta_usage` (repositório) → `uso_api` (catálogo) → interface só carrega números e rótulos de categoria (`app`, `page`, tipo validado/`outro`), datas e contadores; nenhum texto livre vindo da resposta chega a algum desses destinos. Testes automatizados cobrem, no coletor e no catálogo: valores textuais/`NaN`/infinitos, cabeçalhos com token, URL, cookie ou corpo, JSON malformado e profundamente aninhado, cabeçalho de 200 mil caracteres, bytes não UTF-8, tipos de dado inesperados e IDs de conta como chave. Em todos, nem o documento gravado, nem o resumo do catálogo, nem a saída do coletor (stdout/stderr) contêm os marcadores sensíveis. Na interface, todo valor passa por escape (`esc`) e números inválidos viram N/D.

## 5. Compatibilidade e tolerância a falhas
- Campo **aditivo**: registros anteriores seguem sem `meta_usage` (= N/D); o validador existente preserva campos extras e a regra do workflow ("execuções anteriores idênticas") continua valendo.
- `observe()` engole qualquer erro; o `summary()` na coleta é protegido: falha ⇒ a execução é gravada **sem** `meta_usage` e a coleta válida segue. Clientes substitutos sem `usage` (testes antigos) continuam funcionando.
- Sem requisições adicionais: os testes comparam o número de chamadas HTTP com `requests_used` e verificam o orçamento.

## 6. Status das coletas
Seção "Consumo observado da API (Graph)": tabela por categoria (aplicativo, página, cada caso de uso) × `call_count`, `total_cputime`, `total_time`, com nível por linha e geral.

**Classificação.** O nível geral é pelo **maior percentual observado entre todas as dimensões disponíveis** (aplicativo, página e cada caso de uso × as três métricas); uma dimensão ausente não anula as presentes e zero legítimo é 0%, não N/D. Os limites abaixo são **critérios internos de monitoramento preventivo, não limites oficiais da Meta**, e estão identificados assim na página, no `status-config.json` e aqui. No catálogo, `uso_api.nivel` e `uso_api.maior_percentual` trazem o mesmo cálculo.

| Nível | Regra (limites **internos preventivos**, não oficiais da Meta) |
|---|---|
| Normal ✔ | < 50% |
| Atenção ! | 50% a < 80% |
| Crítico ✖ | ≥ 80% |
| N/D – | sem informação (nenhuma medição) |

**Atualidade.** A página mostra a data e hora (Brasília) da **última medição válida** (`ultima_medicao`) e, quando ela tem mais de `consumo_api.desatualizada_horas` (**6 h**, o dobro da cadência de 3 h) — ou a data é inválida/futura —, troca o selo para **"Desatualizado"**, exibe "Medição desatualizada. A última medição válida é de … (há N h) e não representa o consumo atual." e nunca apresenta o valor como atual. O catálogo também grava `ultima_execucao` (fim da última coleta), para distinguir "coleta recente sem cabeçalhos" de "coleta parada".

**Cobertura.** O catálogo traz `respostas_total` (respostas da API recebidas nas execuções das últimas 24 h) e `respostas_com_cabecalho` (as que trouxeram cabeçalhos de uso válidos), mais `cobertura`: `integral` (todas as respostas e todas as execuções da janela com cabeçalho válido), `parcial` (parte sem cabeçalho válido, inclusive execuções sem medição) ou `nenhuma` (nenhum cabeçalho válido; aparece como "ausente"). A página mostra "X de Y respostas da API trouxeram cabeçalhos de uso válidos (P%)" e, quando não integral, a ressalva em negrito: **"Consumo baixo com cobertura parcial não garante disponibilidade da API."** Nesse caso o selo de normalidade fica cinza ("Baixo, cobertura parcial"), nunca verde; consumo atenção/crítico continua sendo sinalizado normalmente.

Informativa: **não** altera a classificação das fontes, o resumo nem o contador do menu. Limites em `status-config.json` → `consumo_api`.
Exemplo visual (valores de **fixture de teste**, não medições reais): `capturas-uso-api/uso-api-1366.png` e `uso-api-390.png`.

## 7. Como usar a informação
Hoje todas as execuções anteriores são N/D (a seção mostrará "Sem informações de uso" até a primeira coleta com a instrumentação). Após o merge, cada coleta de 3 h passa a registrar os percentuais; se a Meta enviar os cabeçalhos, a página e o avaliador do experimento horário (PR #44, `scripts/avaliar_cadencia_stories.py`) poderão usar `meta_usage` — essa ligação é **etapa futura** e não faz parte deste PR. Se a Meta não enviar os cabeçalhos (algumas respostas não os trazem), a página continuará em N/D, o que também é uma informação (e justifica a verificação manual no painel da Meta).

## 8. Interação com o PR #44 (anotação para a revisão; PR #44 não é alterado)
O PR #44 (`decidir_publicacao_catalogo.py`) ainda não está na `main`. Quando ambos forem mesclados, `uso_api` muda a cada coleta. Orientação documentada (a ser aplicada lá, depois de seu merge):
- **Volátil para atualizações rotineiras:** `uso_api` (valores máximos, contagens, `ultima_medicao`, `ultima_execucao`, `respostas_*`) pode ser ignorado ao decidir se uma mudança *apenas rotineira* do catálogo deve ser publicada, preservando o intervalo mínimo de publicação.
- **Atualização imediata** (não volátil) quando houver: (1) **mudança de classificação** — `uso_api.nivel` muda (`nd`/`normal`/`atencao`/`critico`) ou `cobertura` muda de/para `nenhuma`; (2) **consumo crítico** (`nivel = "critico"`, em qualquer coleta enquanto durar); (3) **recuperação** — saída do nível crítico/atenção para um nível inferior.
Assim o painel não atrasa um alerta, e coletas normais não geram commits só por variação de percentual.

## 9. Reversão
Reverter o PR (um merge commit). Os registros já gravados com `meta_usage` continuam válidos (campos extras são preservados pelo validador) e nenhum dado é perdido ou reescrito. Reversão parcial: remover só a seção do Status (a coleta continua gravando o campo, inofensivo).
