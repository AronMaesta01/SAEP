# Requisitos e modelo de dados

## Requisitos funcionais

| ID | Requisito |
|---|---|
| RF-01 | Permitir que usuários ativos entrem com usuário e senha; credenciais inválidas devem apresentar erro sem revelar qual campo falhou. |
| RF-02 | Encerrar a sessão após período configurável sem atividade e oferecer saída explícita. |
| RF-03 | Exibir o nome do usuário autenticado e navegação para visão geral, agendamentos, tutores e pacientes. |
| RF-04 | Cadastrar e editar tutores, validar CPF e evitar CPF duplicado. |
| RF-05 | Buscar tutores por nome, e-mail, telefone e CPF exato, atualizando a listagem após confirmação. |
| RF-06 | Cifrar CPF em repouso e exibi-lo mascarado nas telas. |
| RF-07 | Cadastrar pets associados obrigatoriamente a um tutor existente. |
| RF-08 | Cadastrar agendamentos vinculados a um pet, com data, horário e motivo. |
| RF-09 | Listar agendamentos em ordem de mês e data, incluindo dados do pet e do tutor. |
| RF-10 | Alterar a data e o horário de um agendamento e persistir a atualização. |
| RF-11 | Inicializar o banco com pelo menos três usuários, tutores, pets e agendamentos. |

## Requisitos não funcionais

- RNF-01: utilizar hash de senha e cifragem autenticada para dados pessoais sensíveis.
- RNF-02: proteger formulários de alteração com token CSRF e cookies de sessão `HttpOnly` e `SameSite`.
- RNF-03: manter chaves criptográficas fora do controle de versão e configurar HTTPS em produção.
- RNF-04: persistir os relacionamentos com chaves primárias e estrangeiras.
- RNF-05: tratar este sistema como ponto de partida técnico; implantação real exige gestão de acesso, backup, retenção e processos LGPD próprios.

## Diagrama entidade-relacionamento

```mermaid
erDiagram
    USER {
        int id PK
        string username UK
        string display_name
        string password_hash
        boolean active
    }
    TUTOR {
        int id PK
        string name
        binary cpf_encrypted
        string cpf_digest UK
        string phone
        string email
        datetime created_at
    }
    PET {
        int id PK
        int tutor_id FK
        string name
        string species
        string breed
        date birth_date
    }
    APPOINTMENT {
        int id PK
        int pet_id FK
        datetime scheduled_at
        string reason
        string status
    }
    TUTOR ||--o{ PET : responsavel_por
    PET ||--o{ APPOINTMENT : recebe
```

## Entidades e regras

- `User`: conta de acesso; `username` é único e a senha nunca é armazenada em texto aberto.
- `Tutor`: dados de contato; `cpf_encrypted` contém o CPF cifrado com Fernet e `cpf_digest` contém HMAC-SHA-256 para unicidade e busca exata. O digest também é dado pseudonimizado e deve receber proteção equivalente.
- `Pet`: possui exatamente um tutor (`tutor_id` obrigatório). Um tutor pode responder por vários pets.
- `Appointment`: pertence a exatamente um pet. Um pet pode ter vários agendamentos.
- A ordenação mensal da agenda segue o mês do calendário e, dentro do mês, a data e o horário.

## Dados de demonstração

`init_db.py` cria três registros para cada tabela. As contas de demonstração compartilham uma senha de teste e os CPFs são dados fictícios de desenvolvimento; não reutilize essa base em produção.