# Avaliação de hospedagem no Supabase (somente leitura)

Consultas feitas apenas em modo leitura: lista de organizações/projetos, plano da organização e tamanho do banco existente (`SELECT`). Nada foi criado, alterado ou migrado.

## Fatos observados
- Organização com **um** projeto (`clipping-unifesspa`, região sa-east-1, ativo), no **plano gratuito**; banco atual ≈ **12,5 MB**; sem os schemas `inst_*`.
- Base institucional completa (2025–2026, dados brutos incluídos) em teste local: ≈ **41 MB** (7,4 mil publicações, ≈ 52 mil medições, ≈ 9 mil valores diários, ≈ 9 mil registros brutos).
- Preços e limites (fontes oficiais consultadas em 19/12/2026): plano gratuito com 500 MB de banco por projeto, pausa por inatividade (cerca de uma semana), sem backups para download; plano Pro a US$ 25/mês por organização, com US$ 10 de crédito de computação, 8 GB de disco, backups diários por 7 dias e sem pausa por inatividade. Valores sujeitos a alteração: confirmar em [supabase.com/pricing](https://supabase.com/pricing) antes de decidir.
- **Não foi possível consultar** (limitação da leitura): o limite de projetos ativos do plano gratuito para esta organização, a situação de faturamento e se o projeto atual já recebe atividade suficiente para não ser pausado.

## Crescimento estimado (ordem de grandeza)
Base atual 41 MB para ~2 anos. Crescimento ≈ 20 MB/ano (publicações, medições, Insights) + snapshots de stories. Projeção: 12 meses ≈ 60 MB; 36 meses ≈ 100 MB; 60 meses ≈ 140 MB; cenário pessimista (3× o ritmo) < 300 MB. Todos abaixo de 500 MB.

## Comparação
| Critério | A. Projeto atual, schemas isolados | B. Projeto separado, gratuito | C. Projeto separado, pago |
|---|---|---|---|
| Segurança | Boa com papéis, mas compartilha o projeto cujo schema `public` é exposto à API | Boa; superfície própria | Boa; superfície própria |
| Isolamento | Lógico (schemas/papéis) | Total | Total |
| Capacidade | Folgada (12,5 + 41 MB de 500 MB) | Folgada | Folgada (8 GB) |
| Custo adicional | 0 | 0 (se o limite de projetos permitir; **não verificado**) | ≈ US$ 25/mês por organização |
| Backups | Sem download no gratuito: usar `pg_dump` agendado | Idem | Diários (7 dias) + `pg_dump` |
| Disponibilidade | Pausa se inativo | Pausa se inativo (7 dias) | Sem pausa |
| Complexidade | Baixa | Média (segundo projeto, segredos) | Média |
| Risco ao painel atual | Médio (mesma instância, mesmo orçamento de conexões/disco) | Baixo | Baixo |
| Manutenção | Uma instância | Duas | Duas |

## Recomendação
Não contratar plano pago agora. Preferir **B** (projeto separado gratuito) para validação, por isolar o risco ao painel e ao RGI; se o limite do plano gratuito impedir um segundo projeto, usar **A** apenas com as migrações 001–005 revisadas, o papel `inst_importador` e sem tocar no schema `public`. Contratar o plano Pro (C) quando a base passar a ser a fonte oficial: o ganho é backup diário e ausência de pausa. Em qualquer opção, manter `pg_dump` agendado e guardado fora do projeto. Nenhuma das opções foi executada.

## Requisitos para criar um projeto (nada foi criado)
- **Disponibilidade do segundo projeto gratuito:** a documentação oficial informa limite de **2 projetos gratuitos ativos por pessoa** (contado para Owners/Admins da organização, em todas as organizações; projetos pausados não contam). Desta organização só se vê 1 projeto; os projetos de outras organizações da mesma conta **não são consultáveis** daqui. Confirmar no painel do Supabase antes de criar.
- **Região recomendada:** a mesma do projeto atual (América do Sul, São Paulo), por latência e proximidade dos usuários.
- **Backup independente:** `pg_dump -Fc` diário por workflow agendado com credencial somente-leitura, arquivo cifrado guardado fora do repositório público e do projeto (armazenamento privado da instituição); retenção mínima de 30 dias; verificação semanal por restauração em banco temporário.
- **Restauração testada:** demonstrada em banco temporário (12 tabelas com contagem e md5 iguais; proteções ativas após restaurar). A restauração em Supabase real só será testada em projeto descartável.
- **Credenciais:** uma credencial por papel (importador, homologador, leitura administrativa); nenhuma chave de serviço em código ou no navegador; segredos apenas em segredos do GitHub/gestor; rotação a cada 90 dias e ao trocar de responsável; o papel público não tem login.
- **Alternativa sem segundo projeto:** schemas `inst_*` no projeto atual com os mesmos papéis, sem tocar no schema `public` e com `pg_dump` externo antes de qualquer migração.
