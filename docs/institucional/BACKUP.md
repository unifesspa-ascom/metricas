# Backup institucional (arquitetura aprovada em 19/12/2026)

Repositório privado e independente **`unifesspa-ascom/metricas-backup`** (modelo em `backup-repo/` neste repositório). Não usa nem altera o `clipping-backup`, o Clipping, o Drive por credencial nem serviço pago.

| Camada | Detalhe |
|---|---|
| Diário | Artefato privado do GitHub Actions, criptografado (`age`), manifesto SHA-256, **retenção de 30 dias** (expira sozinho) |
| Mensal | Arquivo `mensal/inst-AAAAMM.dump.age` + manifesto no Git do repositório de backup; recuperável por qualquer execução válida do mês, sem duplicar |
| Segunda cópia | Mensal baixado manualmente e guardado no Google Drive pessoal da responsável (cifrado; inútil sem a chave) |
| Validação | `pg_dump` (login `inst_backup`, só leitura, via Session pooler) → restauração de prova em PostgreSQL 17 temporário → comparação integral → criptografia → conferência |
| Monitoramento | Workflow separado: backup desatualizado (>36 h), última execução falhou, mensal ausente após o dia 5, crescimento do repositório (300/800 MB) e dos artefatos (150/300 MB); abre Issue sem duplicar |
| Chave | Par `age` gerado offline pela responsável (`ferramentas/gerar-chave-age.html`); só a pública vai ao GitHub; privada com duas pessoas + cópia offline |

## Cotas e custo (verificação)
- GitHub Free: artefatos e Packages compartilham **500 MB**; 2.000 minutos/mês em repositórios privados ([documentação de cobrança](https://docs.github.com/en/billing/concepts/product-billing/github-actions)). Excedentes são cobrados; por isso **não há gasto autorizado** e o limite de gastos deve ficar em **US$ 0**.
- Uso projetado: dump cifrado de ~2,7 MB (dados reais) → 30 diários ≈ **80 a 160 MB** (se a conta for Free, até 1/3 da cota) e mensais ≈ **35 MB no 1º ano, 124 MB em 3 anos, 239 MB em 5 anos** no Git, abaixo da recomendação de 1 GB por repositório ([limites](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)).
- Minutos: ≈ 6 a 8 min por execução × 30 ≈ 200 min/mês (10% de 2.000).
- O plano e o consumo **da organização** só podem ser confirmados por quem administra a organização (Configurações → Cobrança → Uso); não são acessíveis pela API desta sessão. Se a cota compartilhada já estiver alta, o alerta de artefatos avisa a 150 MB e o diário pode passar a semanal sem perder o mensal.

## Recuperação
Ver `backup-repo/RECUPERACAO.md`. Ensaio automatizado cobre dump → criptografia → integridade → descriptografia → recriação de papéis → restauração integral → comparação de dados, funções, permissões, índices, sequências e gatilhos → proteções.

## Estado
Preparado e **desativado**. Nenhum segredo cadastrado; nenhum agendamento ativo. Passo a passo para a responsável: `ROTEIRO_USUARIA.md`.

## Segredos sem Environments (plano gratuito)
Environments com segredos próprios e restrição de branch **não estão disponíveis em repositório privado no plano gratuito do GitHub** (nem proteção de branch). Alternativa adotada, sem custo: segredos de repositório usados só pelo job `diario`, com trava por repositório, branch `main` e interruptor `BACKUP_HABILITADO`; gatilhos apenas manual/agendado; login do banco somente leitura (`inst_backup`); repositório privado, sem forks e sem colaboradores com escrita. **Risco residual:** quem tiver escrita no repositório poderia criar uma branch com workflow alterado e ler os segredos; por isso o acesso deve ficar restrito à responsável. Em plano pago, reintroduzir o Environment é um ganho adicional.
