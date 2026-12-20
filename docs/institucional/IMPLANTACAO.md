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

## Proteções efetivas do banco × verificações do CLI
| Proteção | Onde é aplicada | Efetiva sem o CLI? |
|---|---|---|
| Tabelas brutas, medições, séries diárias, histórico, auditoria, decisões e identificadores só de inclusão (gatilhos) | Banco | Sim, vale para qualquer cliente, inclusive o proprietário |
| Publicação nunca excluída; vazio não substitui valor; mudança de disponibilidade exige evidência | Banco | Sim |
| Homologado imutável; correção só por `inst_hom.rectify` (nova versão); período fechado só aceita retificação | Banco | Sim |
| Papéis `inst_publico`, `inst_importador`, `inst_homologador`, `inst_leitor_admin` com privilégio mínimo; `PUBLIC` sem acesso | Banco | Sim |
| Público só enxerga `public_occurrence` e `public_indicator` (indicador homologado **com decisão explícita de publicação**) | Banco | Sim |
| Recusa de DSN do Supabase sem `INSTITUCIONAL_PERMITIR_PRODUCAO` | CLI | **Não** — é apenas uma salvaguarda contra acidente |
| Planilha interna recusa caminho público | CLI | **Não** |

A variável de ambiente nunca é a única barreira: na implantação a credencial de escrita em produção só deve existir no ambiente autorizado,
e a conexão de importação usa o papel `inst_importador` (sem poder de homologar, apagar ou publicar).

## Backup e restauração (demonstrado em banco temporário)
`pg_dump -Fc` → `createdb restaurado` → `pg_restore`; confere contagem e `md5` do conteúdo de 12 tabelas (bruto, tratado, medições, auditoria, homologação) e
verifica que as proteções continuam ativas no banco restaurado (`tests/test_institucional_papeis_backup.py`). Em produção usar backup diário do provedor **e** um `pg_dump` agendado guardado fora do projeto.

## Custos e escolha do Supabase
Ver `docs/institucional/SUPABASE.md`.

## Pendências que dependem de decisão
Ver o relatório da Entrega 1.

## Situação após os merges (19/12/2026)
Os PRs #50, #47, #48 e #49 foram integrados à `main` por merge commit, com CI verde em cada etapa. Nenhum arquivo de `dados/`, `historico/data/`, `scripts/` ou coletor foi alterado; a única mudança em `.github/workflows` é a dependência `psycopg2-binary` do job de testes. A base **não** foi implantada em nenhum Supabase.

**Planilha pública:** consome somente `inst_hom.public_indicator` e `inst_core.public_occurrence`, gerada com o papel `inst_publico`; uma retificação não herda a autorização de publicação.

**Reversão dos merges:** `git revert -m 1 <merge commit>` na ordem inversa (#49, #48, #47, #50). São arquivos novos; o painel, o RGI e o Status não dependem deles.
