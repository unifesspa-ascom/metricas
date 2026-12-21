# Indicadores na Análise e nos Relatórios

## Conferência

Abra `analise.html?ano=2026&tipo=trimestre&tri=3&rede=instagram&aba=stories`.
A contagem de Stories considera IDs distintos no inventário carregado pelo painel. Na referência histórica desse trimestre há 425 Stories e cinco respostas com cobertura de 425/425. O valor de uma célula preenchida com zero é preservado como informado pela fonte. A procedência de um zero histórico exige verificação na exportação original.

Ao selecionar **Montar relatório** na aba Stories, a prévia começa apenas com essa seção. Os modelos Gerencial e Completo incluem também as ações nas publicações. O modelo Executivo conserva a seleção anterior. Impressão e download dependem de um comando explícito.

Para verificar a independência dos filtros, selecione Reels em Desempenho no mesmo período e abra o relatório Completo. A quantidade de publicações do feed e os salvamentos do Excel devem coincidir com a tela. Os 425 Stories permanecem no período. A consulta da audiência é independente do período e os detalhes da conta ignoram o formato do feed.

## Escopo e interpretação

- O filtro de formato atua sobre as publicações do feed e os reels em Análise e na página Relatórios. O diálogo de PDF rápido das páginas de rede continua com o escopo anterior.
- Cada rede tem seu próprio quadro e sua própria aba no Excel. A fração de cobertura compara registros com valor e registros observados. A completude do inventário não pode ser inferida dessa fração.
- A ausência de registros ou valores aparece como n/d. Um total com cobertura incompleta descreve apenas o subconjunto medido. Não há extrapolação.
- Toques para avançar, voltar e saídas vêm de campos específicos do Metricool. A navegação histórica agregada aparece separadamente quando informada. Não se soma o agregado aos componentes. Respostas, comentários, impressões e visualizações permanecem separados.
- Visualizações podem incluir repetições. Não há soma de alcance, usuários únicos ou seguidores entre redes. Seguimentos atribuídos a conteúdo descrevem ações informadas na origem e não representam o saldo da conta.
- A ressalva sobre comentários considera julho a outubro de 2026 como período de atenção. Não estabelece datas de bloqueio por publicação.
- A implementação reaproveita a carga do painel e os cálculos de métricas já existentes. Não contém mudanças na coleta, nas permissões ou no banco. Para reverter, reverta o commit da interface.
