# Contas e credenciais

O ConfereVision tem dois tipos de conta: usuários comuns, que se cadastram pela tela pública, e administradores, criados internamente por quem opera o serviço com o comando `python manage.py bootstrap_admin`.

Este repositório não contém senhas, tokens nem contas de demonstração com credencial publicada. As variáveis sensíveis (`SECRET_KEY`, `DATABASE_URL` e afins) ficam apenas nas configurações de ambiente da hospedagem. O arquivo `.env.example` lista só os nomes das variáveis, sem valores reais.
