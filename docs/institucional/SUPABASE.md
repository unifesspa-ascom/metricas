# Hospedagem da base institucional (Supabase) — critérios genéricos

Este documento é público. Dados operacionais (projetos, regiões, tamanhos, limites da conta) ficam em documentação privada da instituição.

## Princípios
- A base institucional **não** compartilha banco com o RGI/stories: preferir um projeto separado em plano gratuito; alternativa: schemas `inst_*` isolados, sem tocar no schema `public`.
- Nenhum plano pago sem decisão expressa. Limites e preços mudam: conferir a página oficial de preços antes de decidir.
- A capacidade do plano gratuito (ordem de centenas de MB por projeto) é folgada para o volume previsto; o crescimento é lento e deve ser monitorado.
- Limitações do plano gratuito a considerar: pausa por inatividade e ausência de backup para download.

## Pré-requisitos antes de criar qualquer projeto
1. Confirmar no painel do provedor se a conta ainda pode criar um projeto gratuito (o limite é por pessoa, somando organizações).
2. Definir região próxima dos usuários.
3. Definir backup independente, restauração testada e política de credenciais (abaixo).
4. Obter autorização expressa para criar o projeto e aplicar migrações.

## Backup externo
- `pg_dump -Fc` diário, por rotina agendada com credencial somente leitura.
- Arquivo **criptografado** antes de sair do ambiente, guardado em armazenamento privado fora do provedor e do repositório; chaves de criptografia guardadas separadamente.
- Retenção mínima de 30 dias (diários) e 12 meses (mensais).
- Monitoramento: a rotina falha de forma visível (alerta por e-mail/issue) se o arquivo não for gerado, estiver vazio ou for menor que o esperado.
- Verificação periódica: restaurar em banco temporário e comparar contagens e somas de verificação.

## Restauração
Demonstrada em banco temporário (contagem e `md5` de 12 tabelas iguais; proteções ativas após restaurar). Em produção, ensaiar sempre em projeto descartável.

## Credenciais
Uma credencial por papel (`inst_importador`, `inst_homologador`, `inst_leitor_admin`); `inst_publico` sem login. Nenhuma chave de serviço no código, no navegador ou no repositório; segredos apenas em cofre/segredos da automação; rotação periódica e na troca de responsáveis.
