# Proposta: arquitetura e migração do armazenamento de stories (sem implementação)

Data-base: 18/12/2026. **Nenhuma estrutura foi alterada.** Este documento aguarda sua autorização (D7).

## 1. Situação medida

`dados/stories.json` é um livro-razão append-only (execuções e snapshots por story), lido e escrito em
bloco por `update_stories.py`, validado por `update-stories.yml` e consumido por `stories_snapshot.py`
(RGI e Supabase) e por `audit_sources.py`. O painel **não** lê esse arquivo no navegador; usa resumos
do Supabase.

| Data (commit) | Tamanho | Execuções | Stories | Snapshots |
|---|---:|---:|---:|---:|
| 14/12 (`4d5b181`) | 386 KB | 60 | 197 | 343 |
| 16/12 (`36f0e9c`) | 398 KB | 62 | 206 | 352 |
| 17/12 (`HEAD`) | 427 KB | 66 | 219 | 381 |

Cerca de 1,15 KB por snapshot; 23 KB compactado (gzip). Crescimento observado: ~14 KB/dia.
**Projeção (estimativa, não medição):** ~5 MB/ano no ritmo atual; até ~20 MB/ano se cada story
receber snapshots a cada 3 horas durante 24 h. Impacto principal: tempo de checkout e commit nos
workflows, diffs, backup e a leitura integral a cada ciclo; o navegador não é afetado.

## 2. Proposta

Particionar por **trimestre da publicação**, preservando o livro-razão atual como fonte de verdade:

- `dados/stories/AAAA-qN.json`: stories publicados no trimestre e seus snapshots.
- `dados/stories/runs-AAAA-qN.json`: execuções do trimestre.
- `dados/stories/index.json`: versão do esquema, trimestres, contagens e SHA-256 de cada parte.
- `dados/stories.json`: **mantido** durante a transição como arquivo de leitura/compatibilidade.

Regras preservadas: append-only, um push comum sem force, validação de que snapshots anteriores não
mudam, `source.api_version` imutável, coleta parcial nunca substitui valor confirmado.

## 3. Migração em fases (cada fase reversível)

1. **Leitor duplo** (`stories_snapshot.py`, `audit_sources.py`, `stories_alert.py`): ler o formato novo
   quando existir, senão o atual; testes comparando o resultado nos dois formatos.
2. **Gerador somente leitura:** script que deriva as partições do arquivo atual e **prova a equivalência**
   (mesmos IDs, snapshots e hash dos valores confirmados). Sem gravar no repositório até aprovação.
3. **Coletor em modo duplo:** grava no formato novo e no atual por um período; o workflow valida os dois.
4. **Corte:** o arquivo único deixa de ser escrito, mantido como histórico. Backup e restauração
   (`clipping-backup`) atualizados para o novo formato.
5. **Reversão:** em qualquer fase, voltar ao arquivo único sem perda, porque ele permanece intacto até a 4.

## 4. Riscos e decisões que dependem de você

- Altera o coletor e o workflow de stories (rotina de coleta): exige autorização específica.
- O backup privado precisa conhecer o novo layout: depende de acesso a outro repositório.
- Alternativa de menor risco: **adiar** e apenas monitorar o tamanho (o relatório de qualidade do
  coletor já mostra execuções e stories); revisar quando passar de ~2 MB.
