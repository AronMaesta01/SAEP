# Clínica Ipê

Sistema web para organizar tutores, pacientes e agendamentos veterinários. A aplicação usa Flask e SQLite; o CPF é cifrado com Fernet antes de ser persistido, enquanto um HMAC permite impedir duplicidade e fazer busca exata sem guardar o documento em texto aberto.

## Executar localmente

Requer Python 3.11 ou superior.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Copie `.env.example` para `.env`, substitua `CPF_ENCRYPTION_KEY` pela chave gerada e defina um valor aleatório longo para `SECRET_KEY`. Preserve a chave Fernet: sem ela, os CPFs já cifrados não poderão ser recuperados. Não versionar `.env` nem compartilhar a chave.

```powershell
py init_db.py
py app.py
```

Acesse `http://127.0.0.1:5000`. O script de demonstração cria três usuários, três tutores, três pets e três agendamentos. Para o primeiro acesso: `admin` / `Clinica@123`. Altere as credenciais de demonstração antes de usar em qualquer ambiente real.

`py init_db.py` recria o banco e apaga os dados existentes. Para uma instalação com dados que precisam ser mantidos, não execute novamente esse script.

## Segurança e produção

- Senhas armazenadas com hash seguro do Werkzeug; falhas de login retornam mensagem genérica.
- Sessões renovadas por atividade e encerradas após 20 minutos de inatividade por padrão (`SESSION_MINUTES`). Cookies `HttpOnly` e `SameSite=Lax`; habilite HTTPS e `COOKIE_SECURE=1` em produção.
- Formulários POST verificam token CSRF. CPF cifrado com Fernet e exibido apenas mascarado; o digest HMAC é derivado da chave Fernet para unicidade e busca exata.
- Configure `SECRET_KEY`, `CPF_ENCRYPTION_KEY`, HTTPS, cópias de segurança cifradas e controle de acesso operacional antes de qualquer implantação. Revise retenção, base legal, atendimento aos direitos dos titulares e gestão de incidentes conforme a LGPD.

Consulte [requisitos e modelo de dados](docs/requisitos-e-modelagem.md) para a documentação funcional e o diagrama entidade-relacionamento.