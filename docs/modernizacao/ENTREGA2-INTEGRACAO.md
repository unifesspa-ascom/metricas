# Entrega 2 — integração da base institucional ao painel (preparação)

Estado: **preparada, desligada**. Nada publicado, nada importado, nenhuma alteração no banco real. Desenvolvida e testada só com banco PostgreSQL temporário e dados de teste.

## Decisão de arquitetura
O painel é estático (GitHub Pages). Em vez de o navegador consultar o banco, um **exportador** gera um arquivo estático com o que a instituição **decidiu publicar**, e o painel o lê de forma opcional.

```
inst_hom.public_indicator  --(institucional painel-export)-->  historico/data/institucional-publico.json  --(institucional.js)-->  painel
 (homologado + decisão de publicação)                           (só campos permitidos; fora do Git até autorização)
```

- `institucional/painel.py`: lê **apenas** a visão `inst_hom.public_indicator`. Sem camada bruta, identificadores externos, aprovador, justificativa ou dados pessoais. `validar()` recusa campo fora da lista. Exportação determinística e sem escrita no banco.
- CLI `python -m institucional painel-export --dsn … --saida …` (recusa DSN de produção, como os demais comandos).
- `historico/interface/institucional.js`: leitura, busca (maior versão), apresentação (`n/d`, nunca 0; parcial sempre com cobertura) e conciliação com o valor atual do painel (divergência é mostrada). **`habilitado = false`**: o painel ainda não carrega o módulo nem consulta o arquivo (há teste que garante isso).

## Regras preservadas
Sem somas indevidas (agregação só no banco, `can_aggregate`); ausência ≠ zero; parcial acompanha cobertura; versões e retificações preservadas; o painel atual continua sendo a fonte exibida até a ativação autorizada.

## Testes
`tests/test_institucional_painel.py` (PostgreSQL temporário; 8 casos: vazio, só homologado+decisão, parcial com cobertura, campos restritos, recusa de campo extra, determinismo/sem escrita, papel `inst_publico`, recusa de produção) e `tests/test_institucional_painel_e2.cjs` (6 casos).

## O que falta para ativar (cada item exige autorização)
1. Importação histórica e homologação/decisão de publicação reais (Entrega 1).
2. Gerar o arquivo a partir do banco real e conferir contra o painel (relatório de conciliação).
3. `habilitado = true` + carregar o módulo em `index.html` + incluir o arquivo no catálogo.
4. E4 usa a conciliação para exibir o selo "institucional" por indicador.
