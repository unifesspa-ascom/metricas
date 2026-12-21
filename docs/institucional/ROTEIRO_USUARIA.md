# Roteiro simples: o que falta ser feito por você

Regra de ouro: **nenhuma senha, token ou chave secreta vai para conversa, e-mail ou repositório.** Quando algo for “secreto”, você cola direto no campo do site indicado.
Cada etapa abaixo é independente. Você pode pedir ajuda a alguém da TI para sentar ao seu lado, mas **a pessoa não precisa ver a chave**.

## Etapa 1 — Criar e guardar a chave de recuperação (uma vez, ~10 min)
Sem esta chave, os backups não podem ser abertos. Por isso ela é criada **no seu computador**, sem internet.
1. Quando o repositório `metricas-backup` estiver criado, abra a pasta `ferramentas` e baixe o arquivo `gerar-chave-age.html` (botão “Download raw file”). Abra-o com um duplo clique (abre no navegador).
2. Se quiser, desligue o Wi‑Fi. Clique em **Gerar chave**.
3. Clique em **Copiar chave pública** e cole em um bloco de notas (você usará na Etapa 3). Ela começa com `age1…` e pode ser compartilhada.
4. Clique em **Baixar arquivo da chave secreta**. Salve `chave-secreta-backup.txt` num **pen drive**. Anote o “código de conferência” da tela no rótulo do pen drive.
5. Feche a aba (a página não guarda nada).

**Segunda cópia (obrigatória):** copie o arquivo para um **segundo pen drive** e entregue a uma **segunda pessoa de confiança** (substituta) ou guarde em cofre/armário trancado da Ascom, em local diferente do primeiro. Se possível, guarde também o arquivo no gerenciador de senhas institucional (se houver).
**Nunca** guarde a chave secreta no Drive comum, no e-mail, no GitHub ou em chat. Depois de guardar as duas cópias, apague o arquivo do computador (e esvazie a lixeira).
Teste de guarda: peça à pessoa substituta para abrir o pen drive dela e conferir que o arquivo abre e mostra uma linha começando com `AGE-SECRET-KEY-`.

## Etapa 2 — Conferir que não haverá cobrança (uma vez, ~5 min)
1. No GitHub, entre na organização `unifesspa-ascom` → **Settings** → **Billing and licensing** (Cobrança).
2. Anote o plano (Free/Team) e veja “Usage” de **Actions** e **Packages/storage**. Se o armazenamento já estiver acima de 300 MB de 500 MB, me avise antes de ativar.
3. Em **Budgets and alerts** (limite de gastos), confirme que o limite está em **US$ 0**. Isso impede qualquer cobrança.

## Etapa 3 — Criar o login do backup no Supabase (uma vez, ~10 min)
Você mesma define a senha; ela não passa por mim.
1. Gere uma senha longa e aleatória no seu gerenciador de senhas (ou peça à TI) e guarde-a lá. Ela só será usada nesta etapa e na Etapa 4.
2. No Supabase, abra o projeto **metricas-unifesspa** → **SQL Editor** → **New query**.
3. Cole o texto abaixo, **troque `COLE-AQUI-A-SENHA` pela sua senha** (mantenha as aspas) e clique em **Run**:
```sql
create role inst_backup_login login password 'COLE-AQUI-A-SENHA' in role inst_backup;
```
4. No topo da página do projeto, clique em **Connect** → escolha **Session pooler** (porta 5432). Anote **Host**, **Port** e **User**. O usuário tem a forma `inst_backup_login.<código-do-projeto>`.

## Etapa 4 — Cadastrar os segredos no GitHub (uma vez, ~10 min)
No repositório `metricas-backup`: **Settings** → **Secrets and variables** → **Actions** → aba **Secrets** → **New repository secret** (não use “Environments”: o plano gratuito não oferece em repositório privado).
1. Antes, em **Settings → Collaborators**, confirme que **só você** tem acesso (ninguém mais com permissão de escrita).
2. **New repository secret** quatro vezes (nome → valor):
   - `INST_BACKUP_PGHOST` → o Host
   - `INST_BACKUP_PGPORT` → `5432`
   - `INST_BACKUP_PGUSER` → o User completo
   - `INST_BACKUP_PGPASSWORD` → a senha da Etapa 3
3. Na aba **Variables** da mesma página, crie:
   - `BACKUP_AGE_PUBLIC_KEY` → a chave pública `age1…` (Etapa 1)
   - `CODIGO_METRICAS_SHA` → o código que eu informar (uma linha de 40 letras/números do código revisado)
4. Em **Settings → Actions → General**: “Fork pull request workflows” → desmarque a execução de PRs de fora; “Workflow permissions” → **Read repository contents**; marque a opção de permitir criar issues se pedir.
**Não crie ainda a variável `BACKUP_HABILITADO`.** Ela é o interruptor final.

## Etapa 5 — Ligar e testar (me avise quando as etapas 1 a 4 terminarem)
1. Eu confirmo que o repositório está correto e informo o `CODIGO_METRICAS_SHA`.
2. Você cria a variável `BACKUP_HABILITADO` com o valor `sim`.
3. Em **Actions → Backup institucional → Run workflow**, clique em **Run workflow**. Deve ficar verde em poucos minutos.
4. Eu verifico o resultado e peço a você (ou à TI, com a chave) o **teste de restauração real** descrito em `RECUPERACAO.md`.
5. Só depois de tudo certo você autoriza ligar o agendamento diário (eu faço a mudança no arquivo) e a primeira importação.

## Como acompanhar
- Aba **Actions** do repositório: bolinha verde = ok, vermelha = falhou.
- Receba e-mails: GitHub → seu perfil → **Settings → Notifications → Actions** (marque “Send notifications for failed workflows only”).
- A aba **Issues** mostra “Alerta do backup institucional” quando algo estiver atrasado, falhar ou o espaço crescer demais.

## Como baixar a cópia mensal (todo mês, ~3 min)
1. No repositório `metricas-backup`, abra a pasta **mensal**.
2. Clique no arquivo `inst-AAAAMM.dump.age` do mês e depois em **Download raw file**. Faça o mesmo com o `.json` do mesmo nome.
3. Envie os dois ao seu Google Drive pessoal, numa pasta “Backup institucional (criptografado)”. Eles são ilegíveis sem a chave.
4. Dica: crie um lembrete no calendário no **dia 6 de cada mês**.
