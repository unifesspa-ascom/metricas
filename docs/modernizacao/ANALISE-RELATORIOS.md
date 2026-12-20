# Análise estratégica e Relatórios

A navegação do painel, do RGI e do Status aponta para `analise.html` e `relatorios.html`. Os atalhos históricos de entrada `index.html#strategic-analysis` e `index.html?acao=relatorios` encaminham às páginas correspondentes. O botão do cabeçalho do painel mantém o diálogo de PDF rápido.

## Uso

A Análise traz Desempenho, Destaques, Formatos, Dias e horários, Audiência e Comparativos. Nos recortes mensais e trimestrais, expanda os detalhes na aba Desempenho para abrir os dados complementares do Metricool. A seleção de rede e período vai para a montagem do relatório. O menu das redes conserva a sessão de filtros do painel.

A página Relatórios monta a prévia a cada seleção. Há quatro modelos, sete opções de conteúdo, espaço para considerações, prévia ampliada, versão textual, PDF A4 em imagem, Excel e impressão explícita. Salvar modelo grava no navegador apenas o modelo, as seções e a escolha de redes. As observações ficam na página até a saída. Uma rede explícita na URL tem prioridade sobre o modelo salvo.

## Dados e limites

As páginas usam a mesma carga do painel em `HistoricalDashboard.createSource`. O período começa em 2025. As contagens abrangem todos os formatos de feed e reels por rede. Stories do Instagram têm seção separada. Visualizações incluem repetições. A fração junto à soma representa os registros com valor informado. Nenhum desses totais representa alcance único ou homologação institucional. A classificação dos horários exige fuso explícito no registro. A audiência é uma fotografia datada e independe do filtro. A comparação aplica os critérios de período e presença de dados da E2.

## Integração

A base deste rascunho é o PR #46 em fc9dfa3. A Visão geral permanece como página inicial. A integração institucional continua desligada. Após incorporar o #46, revisar a base e o diff deste PR antes da integração à main.

Para testar localmente, sirva a raiz por HTTP. Execute `node --test tests/*.cjs` e `node --test tests/browser/*.cjs` com as dependências do CI. Os testes de navegador simulam as respostas de stories do Supabase. A reversão consiste em reverter o commit de interface. Nenhuma migração é necessária.
