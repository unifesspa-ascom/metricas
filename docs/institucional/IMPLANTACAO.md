# Implantação, reversão, segurança e custos — Entrega 1

> Nada deste documento foi executado em produção. Qualquer migração no Supabase de produção exige **autorização expressa**.

## Procedimento de implantação (proposto)
1. **Projeto Supabase separado** para a base institucional (não reutilizar o banco do RGI/stories). Criar com região próxima e plano com *backups diários* (Pro).
2. Aplicar `institucional/sql/001…003` com `python -m institucional migrar --dsn <DSN do projeto novo>` (idempotente). Em produção definir `INSTITUCIONAL_PERMITIR_PRODUCAO=SIM-AUTORIZADO` — sem isso o CLI recusa DSN do Supabase.
3. Papéis: `anon`/`authenticated` sem acesso a `inst_raw`, `inst_core`, `inst_hom` (o script revoga). Escrita somente por uma função de serviço usada pelos importadores; leitura pública, se houver, apenas pela visão `inst_core.public_occurrence` e visões homologadas aprovadas.
4. Gerar o manifesto: `python -m institucional manifesto` (em `.institucional-privado/`, fora do Git) e guardar cópia em armazenamento privado externo.
5. Importar: `python -m institucional importar --dsn … --insights-dir <pasta privada dos CSV>`; conferir lotes, duplicatas e sobreposições (`Lotes de importação` na planilha).
6. `python -m institucional semear` (ocorrências) e propor/homologar indicadores **somente com aprovação registrada**.
7. `python -m institucional planilha --variante interna --saida .institucional-privado/…xlsx`.

## Reversão
- Aditivo: nenhum objeto existente é alterado. Reverter = `drop schema inst_raw, inst_core, inst_hom cascade` no projeto novo (ou descartar o projeto) — o painel atual não depende da base.
- Antes de qualquer reversão, exportar `pg_dump` (a camada bruta é a fonte de verdade e é somente inclusão).
- Merge dos PRs é reversível por *revert* (arquivos novos; única alteração existente: uma linha no CI).

## Testes de segurança e integridade (automatizados)
`tests/test_institucional_protecao.py` (20), `…_importadores.py` (10), `…_conciliacao_planilha.py` (8): exclusão e truncamento bloqueados; lote bruto e medições imutáveis; vazio não substitui valor válido; ausência não vira zero; disponibilidade exige evidência; homologado imutável e retificação versionada; período fechado; um registro automático por linha manual; visão pública sem dados administrativos; recusa de DSN de produção e de caminho público para planilha interna; recálculo sem erros (LibreOffice).

## Estimativa de custos operacionais (a confirmar com a tabela vigente dos fornecedores)
- Banco: a base completa 2025–2026 (7,4 mil publicações, 51 mil medições, 8,6 mil valores diários, brutos) ocupa **cerca de 36 MB**; cabe com folga em qualquer plano. Recomenda-se plano pago (≈ US$ 25/mês, valor de referência de lista) apenas por **backups diários e não pausa por inatividade**; o plano gratuito serve para teste.
- Execução: importadores e planilha rodam em segundos; podem usar GitHub Actions (minutos gratuitos do repositório) ou execução local.
- Armazenamento dos arquivos brutos privados: megabytes; custo desprezível.
- Metricool/Supermetrics: custo já existente; a arquitetura permite reduzir a dependência (CSV oficiais do Meta entram por importação).

## Pendências que dependem de decisão
Ver `docs/institucional/README.md` e o relatório da Entrega 1.
