# Planejamento integrado das entregas restantes (20/12/2026)

Referências aprovadas: protótipo do Codex para **Análise estratégica** e **Relatórios** como páginas independentes, com **configuração e pré-visualização antes da impressão** (base: `proposta-modernizacao/prototipo`, rota Relatórios com abas Mensal/Trimestral/Anual e pré-visualização).

| Entrega | Escopo | Depende de | Pode andar em paralelo com | Autorização necessária |
|---|---|---|---|---|
| **Backup** (PR #55) | Ativar e testar recuperação real | Chave `age` (usuária, 21/12), login `inst_backup_login`, segredos, limite US$ 0 | Qualquer desenvolvimento | Ativar; agendar |
| **Entrega 1** — implantação | Importação histórica, homologação, publicação | Backup ativo e teste de recuperação | E3/E4/E5/E7 (usam dados de teste) | Importar; homologar |
| **Entrega 2a** — E3 Visão geral (PR #46) | Revisão e merge | CI do #46 | Tudo | Merge |
| **Entrega 2b** — integração institucional (preparada) | Exportador + módulo do painel desligados | Entrega 1 para dados reais | E4, E5, E7 | Ativar `habilitado` |
| **E4** Facebook/Instagram em abas | Reuso dos blocos atuais, gráficos, selo institucional | #46 (E3) | E5, E7 (contratos de dados comuns) | Merge |
| **E5** Análise estratégica (página independente) | Abas Formatos, Dias e horários, Conteúdos, Entre redes, Perguntas e limites; sem soma indevida | E2 (filtros), contrato de dados | E4, E7 | Merge |
| **E7** Relatórios (página independente) | Configuração (tipo, período, redes, seções) + **pré-visualização A4 antes de imprimir**; números iguais às páginas | E3; usa blocos de E4/E5 | E4, E5 | Merge |
| **E6** Status | Concluída | — | — | — |
| **E8** Homologação e fechamento | Rotina trimestral, acessibilidade, documentação | Entregas 1 e 2 | — | Homologar |

## Trilhas paralelas
- **Trilha A (infraestrutura, depende da usuária):** chave → limite US$ 0 → login read-only → segredos → execução manual → teste de recuperação → autorização de agendamento → importação histórica.
- **Trilha B (painel, independente):** merge #46 → E4 (Facebook e Instagram) ∥ E5 (Análise estratégica) ∥ E7 (Relatórios), compartilhando um **módulo de dados e período comum** (filtros E2) para os três.
- **Trilha C (integração):** Entrega 2b ligada ao final das trilhas A e B, após conciliação.

## Ordem sugerida das próximas sessões
1. E5 e E7 (protótipo aprovado → páginas independentes), em paralelo com E4, sobre a base do #46. 2. Integração institucional ligada após importação e conciliação. 3. E8.

## Restrições vigentes
Backup desativado; sem importação histórica; sem agendamentos novos; sem alteração no Supabase real; sem merge/publicação sem autorização; #44 e coleta de stories (3 h) intactos.
