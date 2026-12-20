# Governança: arquivo CODEOWNERS

## O que este arquivo faz
`.github/CODEOWNERS` declara quem responde por cada área sensível do repositório:
`.github/` (workflows e o próprio CODEOWNERS), `scripts/`, `sincronizacao/`, `institucional/`,
`historico/interface/` e `tests/`.

Sozinho, o arquivo **não bloqueia nada**. Ele serve para o GitHub sugerir automaticamente os
revisores em pull requests e para documentar a responsabilidade.

## Quando a aprovação passa a ser exigida
A exigência só existe depois que um administrador ativar, em uma regra de proteção da branch
`main` (ruleset), a opção de exigir revisão de CODEOWNERS. Isso depende da configuração
posterior da proteção de branch e **não é feito por este PR**.

## Responsável provisório
Há um único responsável habilitado (a conta `nataliatravassos`, administradora). Por isso:

- **Não** exigir aprovação de uma segunda pessoa enquanto não houver outro responsável com
  acesso de escrita. O administrador não deve ficar impedido de aprovar ou mesclar.
- Quando houver um segundo responsável institucional (conta ou equipe com escrita), acrescentá-lo
  em todas as linhas do arquivo e só então avaliar exigir revisão obrigatória.
- Um proprietário listado precisa ter permissão de escrita; caso contrário a linha é ignorada
  pelo GitHub e a tela do arquivo mostra o erro.

## Dados não entram
`dados/` e `historico/data/` são gravados pelas rotinas automáticas (coletores, catálogo,
automação do Metricool) e não constam no arquivo, para não bloquear essas gravações quando a
proteção da branch for ativada. Seu isolamento é tratado no plano de governança (guardas de
escopo e detector).

## Reversão
Apagar `.github/CODEOWNERS` por um commit comum. Nenhum efeito sobre coletas, painel ou dados.
