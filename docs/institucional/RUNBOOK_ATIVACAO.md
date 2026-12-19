# Roteiro técnico de ativação (resumo)

1. Repositório `unifesspa-ascom/metricas-backup` (privado) criado e populado com o conteúdo de `backup-repo/` (Claude, após a criação).
2. Responsável: chave `age` (ferramenta offline), segredos e variáveis, Environment `backup-producao` (`ROTEIRO_USUARIA.md`).
3. Responsável: login `inst_backup_login` no Supabase com senha própria (SQL fornecido no roteiro; a senha não passa pelo chat).
4. Claude: fixar `CODIGO_METRICAS_SHA`, executar o 1º backup manual, conferir e fazer o ensaio de restauração real com a chave (feito pela responsável/TI localmente).
5. Autorização: descomentar `schedule` (backup e monitor).
6. Autorização expressa: primeira importação histórica (backup antes e depois).
