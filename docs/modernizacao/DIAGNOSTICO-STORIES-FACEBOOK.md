# Diagnóstico — stories do Facebook (Metricool → arquivo → Supabase → painel)

Data: 18/12/2026. Somente leitura (consultas `select` ao Supabase, leitura do repositório e do histórico Git). Nenhuma coleta no Metricool, nenhuma gravação, nenhuma alteração de automação, dados ou credenciais.

## 1. Fluxo completo
1. **Metricool** guarda os stories do Facebook (a página publica em Instagram e Facebook).
2. **Automação externa diária (08h BRT), etapa 4** — "stories do Facebook + Supabase": grava `historico/data/metricool-facebook-stories-AAAA-qT.json` no repositório (commit com a identidade do usuário, como os arquivos de Instagram) e sincroniza o resumo no Supabase. *Não há acesso aos logs dessa automação.*
3. **`scripts/facebook_stories_snapshot.py`** compila o arquivo em registros com IDs sintéticos (`fb-story-<timestamp>-<tipo>-<n>`) — o Metricool não fornece ID de plataforma nem métricas desses stories (todas as métricas ficam `null`; só existe contagem). Gera o `upsert` em `metricas_facebook_stories_resumos (ano, trimestre)`.
4. **Supabase** `metricas_facebook_stories_resumos`: uma linha por trimestre; `resumo` = registros; `sincronizado_em = now()` a cada upsert.
5. **Painel** (`app.js`) lê **diretamente o Supabase** (`resumo` + `sincronizado_em`) para os stories do Facebook; `rgi_snapshot.py`/RGI usam o mesmo compilador a partir do arquivo. Se o Supabase falha, o painel avisa "Stories do Facebook indisponíveis neste recorte; lacunas não representam zero".

Consequência importante: **o que o painel mostra depende da sincronização do Supabase, não do commit do arquivo.**

## 2. Datas comprovadas

| Marco | Valor | Fonte |
|---|---|---|
| Última publicação observada (story mais recente) | **15/12/2026**, 22:39:02 (horário reportado; fuso não confirmado) | arquivo e Supabase (mesmo valor) |
| Última coleta comprovada | **16/12/2026** (`collected_on` / `metricool_coleta`) | arquivo e Supabase |
| Última atualização do arquivo | **16/12/2026 16:29 BRT** — único commit do arquivo (PR #22, integração) | histórico Git |
| Última sincronização com o Supabase | **16/12/2026 19:27:30 UTC (16:27 BRT)**, ~2 min antes do commit | `sincronizado_em` |
| Registros | 218 (150 foto, 68 vídeo), 1 linha (2026 T4) | arquivo = Supabase |

**Arquivo e Supabase concordam exatamente** (data, quantidade e último registro): não há divergência entre eles; ambos estão congelados no instantâneo manual da integração. Não existem commits "Atualiza metricool-facebook-stories…" em 17 ou 18/12, ao contrário do arquivo de stories do Instagram (commits em 16, 17 e 18/12 08h).

## 3. A ausência de atualização não prova ausência de publicações
Evidência de que **provavelmente houve novos stories** em 16–18/12:
- Em 23 dos 24 dias com atividade comparável (16/11 a 15/12), os dias com stories no Facebook coincidem com os do Instagram (sempre que há FB, há IG; só 16/11 teve IG sem FB). A contagem diária é idêntica em 11 dos 24 dias e próxima nos demais (ex.: 14/12: 4/4; 15/12: 6/6; 03/12: 16/18).
- O Instagram teve **10 stories em 16/12 e 3 em 17/12** (arquivo Metricool do IG). Pelo padrão acima, é provável que o Facebook também tenha tido stories nesses dias.
- Isto é **inferência**: sem consultar o Metricool, não é possível afirmar quantos stories do Facebook existem desde 16/12. A consulta não foi feita (seria uma coleta real). Pode ser feita sob autorização, apenas leitura.

## 4. Causa — o que está e o que não está confirmado
**Confirmado**
- O fluxo não atualizou o arquivo nem o Supabase desde 16/12 (16:27–16:29 BRT).
- O compilador e os dados atuais são compatíveis (ver §5); o problema não é incompatibilidade do arquivo existente.
- O painel e o catálogo classificam como **atraso** (regra de 36 h): a última evidência é de 16/12 e o prazo já passou.

**Hipóteses (não confirmáveis sem os logs/estado da automação)**
1. A etapa 4 foi configurada junto da integração de 16/12 e **ainda não rodou de forma agendada** (o conjunto das oito etapas foi descrito à época; a 4 pode não ter sido incluída na execução diária).
2. A etapa 4 roda, mas **falha** em algum ponto (leitura do Metricool, gravação do arquivo ou upsert) sem notificação.
3. A etapa 4 roda, mas **não encontrou alterações** a gravar (improvável, dado o padrão do Instagram).
4. Credencial/permissão do Metricool específica para Facebook ausente ou expirada.
Dependências da etapa 4: acesso de leitura ao Metricool (Facebook), permissão de commit no repositório, permissão de escrita (`upsert`) em `metricas_facebook_stories_resumos`, e estar listada na automação diária. Como validar sem alterar nada: ver o histórico de execuções da automação.

## 5. Compatibilidade dos arquivos
`facebook_stories_snapshot.py` rejeita o arquivo inteiro (`ValueError`, e portanto bloqueia a sincronização) se: `schema_version != 1` ou `source != 'Metricool'`; data inválida; `timestamp_reported` fora de `AAAAMMDDHHMMSS`; data do story ≠ data do horário; story posterior a `collected_on`; story fora do trimestre do nome; `media_type` diferente de `photo`/`video`/`unknown`. O arquivo atual atende a todas as regras. **Riscos de compatibilidade futura:**
- Um novo valor de `media_type` no Metricool (ex.: "carousel", "reel") **quebraria toda a sincronização** do trimestre, em vez de ignorar um registro.
- Na virada do trimestre (01/01/2027) é preciso criar `metricool-facebook-stories-2027-q1.json`; se a automação continuar gravando no arquivo de 2026 Q4, o validador rejeita (`Story fora do período`).
- Trimestres presentes em `manifest.json › periods` (consolidados) são ignorados pelo compilador.
O catálogo (E6) já valida estrutura mínima, fonte e período do arquivo.

## 6. Riscos de duplicidade e perda
- **Duplicidade:** IDs são sintéticos (`timestamp + tipo + ocorrência`). Como o upsert **substitui o trimestre inteiro** (`on conflict (ano, trimestre) do update`), reexecutar não duplica. Dois stories distintos no mesmo segundo e do mesmo tipo recebem `-1`, `-2` (multiplicidade preservada); não há colisões atuais (0 chaves repetidas).
- **Perda:** o upsert sobrescreve o resumo com o conteúdo do arquivo. Se o arquivo vier **incompleto** (ex.: janela parcial do Metricool em vez do trimestre completo), registros anteriores **desaparecem** do Supabase; não há versionamento do resumo. Recomenda-se que a automação grave sempre o trimestre completo e que haja um teste de "não diminuição" (nº de registros ≥ anterior) — proposta, sem implementação aqui.
- **Sem métricas:** não há alcance/visualizações de stories do Facebook (campos `null`); o painel mostra contagem, nunca zero inventado.
- **Observação sobre o Instagram (achado novo):** o Supabase de stories do **Instagram** está com `sincronizado_em` 17/12 11:43 UTC, `metricool_coleta` 17/12 e último registro de 16/12, enquanto o arquivo foi atualizado em 18/12 08:10 BRT. Ou seja, **na execução de 18/12 a etapa de sincronização com o Supabase do Instagram ainda não aparece**. Isso ainda está dentro do limite de 36 h (o catálogo mostra "atualizada"), mas **passará a "atraso" em breve** se não houver sincronização; vale incluir na verificação da automação.

## 7. Recomendações
1. **Verificar a automação externa** (histórico de execuções da etapa 4 e, para o Instagram, da sincronização Supabase de 18/12). É a única forma de confirmar a causa.
2. Se necessário, **executar a etapa 4 manualmente uma vez** e conferir: novo commit do arquivo, `sincronizado_em` atualizado, contagem ≥ 218. (Fora do escopo desta etapa; requer autorização.)
3. Para evitar recorrência: guardar o trimestre completo a cada execução; tratar `media_type` desconhecido como `unknown` em vez de recusar o arquivo; criar o arquivo do novo trimestre antes de 01/01/2027; incluir um carimbo de execução da automação (ex.: arquivo de heartbeat) para o catálogo distinguir "automação não rodou" de "sem novas publicações".
4. Manter o painel como está: a regra de 36 h classifica como atraso e preserva os dados válidos com a data.
