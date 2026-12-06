# Registro de incidente: indisponibilidade em 06/12/2026

## Resumo

Depois do deploy de produção do PR #53, o ConfereVision respondeu com erro 500 nas páginas que usam o banco e o endpoint `/healthz` informou indisponibilidade.

## Impacto

- Janela: das 15:03 às 15:14 (horário de Brasília) em 06/12/2026.
- Login, área do usuário e painel administrativo ficaram indisponíveis, porque dependem do banco.
- A falha foi de conexão com o banco. Não há indício de perda ou alteração de dados.

## Causa

A senha do papel de banco usado pela aplicação divergiu do valor da variável de ambiente de produção. O servidor subia normalmente, mas toda conexão com o banco era recusada por falha de autenticação. A mudança de código do PR #53 não teve relação com a falha.

## Recuperação

A produção voltou ao deploy anterior pelo rollback da hospedagem. O `/healthz` voltou a responder normalmente.

## Testes

Depois da recuperação foi verificado o `/healthz` na URL final de produção.

## Prevenção

- Validar o login real na URL final antes de promover qualquer deploy que dependa de mudança de credencial ou de variável de ambiente.
- Alterar a credencial do banco e a variável de ambiente na mesma janela, com a conexão testada antes da promoção.
- Manter sempre um deploy anterior pronto para rollback.
