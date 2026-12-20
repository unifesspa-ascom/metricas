# Frente B — sincronização dos resumos públicos

**Proposta em revisão.** A primeira versão só declara disparo manual. Os eventos automáticos estão comentados e as duas variáveis de liberação ficam ausentes. Nenhuma mudança na tarefa externa, em credenciais, papéis, RLS ou dados é necessária para revisar o PR.

## Responsabilidades e limite de atuação

| Origem | Produz | Quem continua responsável |
|---|---|---|
| Metricool | Público, feed, Stories, seguidores, colaborações, estratégia | Tarefa do ChatGPT, etapas 1, 2, 3A, 4A e 6–8 |
| Meta | Inventários de publicações e Stories | Coletores atuais |
| GitHub Actions | Resumos do exercício atual com os arquivos da main | Este fluxo, somente depois da homologação |
| Supabase | Leitura pública que alimenta Stories e RGI | As mesmas três tabelas do painel |
| Status | Catálogo, datas e avisos | Fluxo de catálogo existente |

A tarefa do ChatGPT ainda faz 3B, 4B e 5. Na transição, **retirar apenas essas gravações antes de liberar a escrita nova**. Nunca manter dois gravadores. Um erro de coleta no Metricool continua exigindo recuperação na origem. A sincronização não consulta as APIs sociais, não preenche lacunas e não mede a completude do inventário.

## Regras

- Reutilizar os compiladores do repositório. Respeitar os períodos consolidados. Não recalcular no banco anos anteriores, inclusive na virada de ano. Correções do exercício encerrado exigem procedimento separado.
- Conservar IDs de Stories, multiplicidade do Facebook e métricas preenchidas, inclusive zeros. Bloquear fonte anterior, perda de valores, mudança de versão, queda do RGI por rede/trimestre/formato ou divergência das quantidades de Stories. A distribuição entre fontes pode mudar após conciliação por ID. O RGI agregado não permite detectar trocas de IDs do feed com contagens idênticas.
- Uma última coleta Meta incompleta bloqueia o lote. A ausência de dados de um trimestre novo exige verificação. Atraso sozinho gera alerta, sem impedir que os demais dados válidos avancem. A referência do Metricool é hoje ou ontem em Belém, a da Meta é de até seis horas. Não confundir essa checagem operacional com os limites do Status.
- Os três destinos usam uma transação serializável, trava de concorrência e releitura integral antes do commit. Não há DELETE. Linhas idênticas não recebem nova data. Uma gravação rejeitada desfaz o lote. A verificação REST ocorre depois do commit, com a mesma configuração pública usada pelo painel. Falha de REST ou de atualidade nesse ponto exige investigação, não significa rollback.
- Em erro, o job separado de alerta procura uma issue aberta do bot pelo título antes de criar outra. Não inclui dados nem credenciais. O alerta pressupõe que o workflow iniciou e que o repositório permite issues. Se a execução nunca começar, o Status e uma conferência externa continuam necessários.

## Ensaio e ativação futura

1. Rodar `python -B sincronizacao/resumos.py` sem conexão. Rodar `python -B -m unittest discover -s tests -p 'test_institucional_sync_resumos.py'` com psycopg2, PyYAML e PostgreSQL 17. Verificar que nenhum teste de integração foi ignorado.
2. Antes de conectar, obter autorização para o ambiente de destino e uma cópia restaurável dos três resumos. Conferir política de branches, acesso de escrita, RLS e privilégios efetivos. Usar login dedicado `metricas_sync` sem administração, heranças amplas ou bypass de RLS. Permitir USAGE do schema, SELECT e INSERT nas três tabelas e UPDATE apenas de resumo e sincronizado_em. Conferir privilégios herdados de PUBLIC e testar a recusa de acesso às tabelas editoriais. Não utilizar postgres ou service_role. Se não for possível isolar o acesso, não ativar.
3. Configurar RESUMOS_DSN exclusivamente como segredo de Actions em ambiente aprovado. Usar database postgres, porta 5432, conexão direta ou pooler de sessão do mesmo projeto configurado no painel. O cliente exige TLS verify-full. Validar a cadeia de confiança, provisionando a CA correta se necessário. Não reduzir o modo TLS. O workflow público requer revisão dos acessos e proteção de alterações antes de cadastrar qualquer segredo.
4. Definir apenas RESUMOS_HABILITADOS=sim e executar compare na main. A transação é somente leitura. Diferença pendente gera falha intencional para revisão. Se nada mudou, conferir também o retorno REST. Conferir o commit de entrada, totais, períodos e alertas.
5. Após aprovação expressa, pausar só as gravações antigas, conferir novamente a main e definir RESUMOS_GRAVAR=sim para um apply manual. Conferir o banco, páginas das redes e RGI. Repetir compare e confirmar ausência de diferenças. O catálogo pode ter rodado antes da gravação. Atualizá-lo pelo fluxo existente e conferir o Pages. Nenhum deploy é disparado pelo script.
6. Em outro PR, revisar e habilitar os gatilhos comentados. Push para arquivos de entrada, conclusão dos dois coletores (commits do GITHUB_TOKEN podem não disparar push), reconciliação diária às 10h37 de Belém. Só consumir arquivos da main, nunca artefatos de branches. Verificar pelo menos dois ciclos, incluindo um sem mudança e uma simulação de falha em ambiente descartável. Conferir os ajustes do teste de desativação nesse PR.
7. Para interromper, desligar RESUMOS_GRAVAR e RESUMOS_HABILITADOS, cancelar execuções pendentes e verificar o último commit do banco. Revogar o login se necessário. Só retomar o processo anterior depois de garantir que não há outra escrita em curso. Reverter o código não restaura dados. Qualquer restauração exige conferência do backup e autorização específica.
