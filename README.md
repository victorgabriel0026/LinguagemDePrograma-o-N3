# Chamada API

Web API REST para gerenciamento de alunos, desenvolvida em Python com Flask.

**Aluno:** Victor Gabriel Cardoso Galvão
**Disciplina:** Linguagem de Programação - Atividade N3 (UNIFASIPE, Análise e Desenvolvimento de Sistemas)

## Resumo

A Chamada API permite cadastrar usuários do sistema, que fazem login e recebem um token JWT. Com o token, é possível cadastrar, consultar, alterar e excluir alunos. Os dados ficam em um banco SQLite acessado com SQLAlchemy. A busca por nome ou curso e a ordenação por nome ou idade são feitas por parâmetros na listagem de alunos.

## Tecnologias

| Pacote | Uso |
|---|---|
| Flask | framework da API |
| Flask-SQLAlchemy | acesso ao banco de dados |
| python-jose | criação e validação do token JWT |
| dynaconf | leitura das configurações |
| werkzeug.security | hash das senhas (já vem com o Flask) |

## Estrutura do projeto

```
.
├── app.py             # código da API
├── conftest.py        # configuração e fixtures dos testes (pytest)
├── pytest.ini         # configuração do pytest
├── requirements.txt   # dependências
├── settings.toml      # configurações gerais
├── .secrets.toml      # chave secreta (não vai para o GitHub)
├── .gitignore
├── README.md
├── testes/
│   ├── test_auth.py   # módulo de autenticação (JWT, register, login)
│   ├── test_alunos.py # validação, CRUD, busca e ordenação
│   └── test_erros.py  # tratamento de exceções por código HTTP
└── instance/
    └── app.db         # banco SQLite (criado automaticamente)
```

## Como executar

1. Criar e ativar o ambiente virtual (PowerShell):

```powershell
py -m venv flask_api
flask_api\Scripts\activate
```

2. Instalar as dependências:

```powershell
pip install -r requirements.txt
```

3. Criar o arquivo `settings.toml`:

```toml
[default]
SQLALCHEMY_DATABASE_URI = "sqlite:///app.db"
SQLALCHEMY_TRACK_MODIFICATIONS = false
```

4. Criar o arquivo `.secrets.toml`, gerando uma chave com `python -c "import secrets; print(secrets.token_hex(16))"`:

```toml
[default]
SECRET_KEY = "COLE_AQUI_A_SUA_CHAVE"
ALGORITHM = "HS256"
```

5. Subir o servidor:

```powershell
flask --app app run
```

A API fica em `http://127.0.0.1:5000`. O banco `instance/app.db` e as tabelas são criados na primeira execução.

## Módulos

### 1. Configuração e Banco de Dados
O dynaconf lê `settings.toml` e `.secrets.toml` e entrega os valores ao Flask (`app.config`). O Flask-SQLAlchemy define as tabelas como classes, e `db.create_all()` cria as tabelas ao iniciar.

### 2. Autenticação e Segurança (JWT)
- `POST /register` cadastra um usuário, com a senha salva como hash (`generate_password_hash`).
- `POST /login` confere a senha (`check_password_hash`) e devolve um token JWT válido por 30 minutos.
- `generate_jwt` e `verify_jwt` criam e validam o token.
- O decorator `exige_token` lê o header `Authorization: Bearer <token>` e devolve `401` se faltar ou for inválido. Ele é usado em todas as rotas protegidas.

### 3. Gestão de Usuários
Listar, visualizar, atualizar (username e/ou senha) e excluir usuários. Todas as rotas exigem token.

### 4. Gestão de Alunos
Cadastrar, visualizar, alterar e excluir alunos, com validação dos campos antes de gravar.

### 5. Consulta de Alunos
A rota `GET /alunos` aceita os parâmetros `busca` (nome ou curso, sem diferenciar maiúsculas) e `ordem` (`nome` ou `idade`).

## Modelos de dados

**User**

| Campo | Tipo | Regra |
|---|---|---|
| id | inteiro | chave primária |
| username | texto (80) | obrigatório, único |
| email | texto (120) | obrigatório, único |
| password | texto (255) | obrigatório, guardado como hash |

**Aluno**

| Campo | Tipo | Regra |
|---|---|---|
| id | inteiro | chave primária |
| nome | texto (80) | obrigatório |
| idade | inteiro | obrigatório, maior que 0 |
| curso | texto (120) | obrigatório |
| ra | texto (7) | obrigatório, único |
| cpf | texto (11) | obrigatório, único, 11 dígitos |
| email | texto (120) | opcional |

## Rotas

| Método | Rota | Descrição | Token |
|---|---|---|---|
| POST | `/register` | Cadastra um usuário | Não |
| POST | `/login` | Faz login e devolve o token | Não |
| GET | `/users` | Lista os usuários | Sim |
| GET | `/users/<id>` | Mostra um usuário | Sim |
| PUT | `/users/<id>` | Atualiza username e/ou senha | Sim |
| DELETE | `/users/<id>` | Exclui um usuário | Sim |
| POST | `/alunos` | Cadastra um aluno | Sim |
| GET | `/alunos` | Lista alunos (aceita `busca` e `ordem`) | Sim |
| GET | `/alunos/<id>` | Mostra um aluno | Sim |
| PUT | `/alunos/<id>` | Altera um aluno | Sim |
| DELETE | `/alunos/<id>` | Exclui um aluno | Sim |

### Exemplos de corpo (JSON)

Registro:

```json
{"username": "prof", "email": "prof@teste.com", "password": "123456"}
```

Login:

```json
{"username": "prof", "password": "123456"}
```

Resposta do login:

```json
{"token": "<jwt>", "user": {"id": 1, "username": "prof", "email": "prof@teste.com"}}
```

Aluno (POST e PUT):

```json
{"nome": "Pedro", "idade": 22, "curso": "Educação Física", "ra": "1234567", "cpf": "12345678901", "email": "pedro@teste.com"}
```

### Busca e ordenação

```
GET /alunos                          todos os alunos
GET /alunos?busca=fisio              nome ou curso contém "fisio"
GET /alunos?ordem=nome               ordem alfabética de nome
GET /alunos?ordem=idade              ordem crescente de idade
GET /alunos?busca=a&ordem=idade      busca com ordenação
```

## Códigos de resposta

| Código | Quando acontece |
|---|---|
| 200 | operação realizada (listar, ver, alterar, excluir, login) |
| 201 | usuário ou aluno criado |
| 400 | campo faltando ou inválido, JSON malformado, ou `ordem` diferente de `nome`/`idade` |
| 401 | token ausente, mal formado, inválido ou expirado |
| 404 | usuário, aluno ou rota não encontrados |
| 405 | método HTTP não permitido na rota |
| 409 | username, email, RA ou CPF já cadastrado |
| 422 | usuário ou senha incorretos no login |
| 500 | erro inesperado no servidor |

Todos os erros são devolvidos em JSON, no formato `{"message": "..."}`.

## Tratamento de exceções

Os erros são tratados de forma centralizada em `app.py`, de acordo com o código HTTP:

| Tratador | Código | O que captura |
|---|---|---|
| `ApiError` | 400, 401, 404, 422 | erros previstos pela API (validação, token, recurso inexistente, login inválido) |
| `IntegrityError` | 409 | violação de campo único (username, email, RA, CPF), com `rollback` do banco |
| `HTTPException` | 404, 405... | rota inexistente ou método não permitido, em JSON no lugar da página HTML do Flask |
| `Exception` | 500 | qualquer erro inesperado, registrado no log e sem expor detalhes ao cliente |

As rotas lançam `ApiError(status, mensagem)` quando algo está errado, e o tratador correspondente monta a resposta.

## Testes automatizados

Os testes usam o **pytest** e o cliente de testes do Flask. Eles rodam com um banco SQLite **em memória** e uma chave de teste (definidos no `conftest.py`), então não alteram o `instance/app.db`.

| Arquivo | O que cobre |
|---|---|
| `testes/test_auth.py` | módulo de autenticação: `generate_jwt`, `verify_jwt` (token expirado, chave errada, token inválido), `/register`, `/login`, decorator `exige_token` em todas as rotas protegidas e rotas de usuários |
| `testes/test_alunos.py` | `validar_aluno`, CRUD de alunos, busca, ordenação, 400, 404 e 409 |
| `testes/test_erros.py` | 404 e 405 em JSON, JSON malformado (400), erro inesperado (500 sem vazar detalhes), 409 com rollback |

Para rodar, com o ambiente virtual ativo e na pasta raiz do projeto:

```powershell
pip install pytest
pytest
```

Outros comandos úteis:

```powershell
pytest testes/test_auth.py     # só o módulo de autenticação
pytest -k "login"              # só testes com "login" no nome
pytest -x                      # para no primeiro erro
```

Resultado atual: **75 testes passando**.

## Teste manual das rotas (PowerShell)

Com o servidor rodando em um terminal, use outro terminal:

```powershell
# 1. registrar
Invoke-RestMethod -Method Post -Uri http://localhost:5000/register -ContentType "application/json" -Body '{"username":"prof","email":"prof@teste.com","password":"123456"}'

# 2. login e guardar o token
$r = Invoke-RestMethod -Method Post -Uri http://localhost:5000/login -ContentType "application/json" -Body '{"username":"prof","password":"123456"}'
$h = @{ Authorization = "Bearer $($r.token)" }

# 3. cadastrar um aluno
Invoke-RestMethod -Method Post -Uri http://localhost:5000/alunos -Headers $h -ContentType "application/json" -Body '{"nome":"Pedro","idade":22,"curso":"Educação Física","ra":"1234567","cpf":"12345678901"}'

# 4. listar com busca e ordenação
Invoke-RestMethod -Uri "http://localhost:5000/alunos?busca=ped&ordem=idade" -Headers $h
```

## Fluxo de uma requisição

1. O cliente envia a requisição HTTP.
2. Se a rota é `/register` ou `/login`, a API valida o JSON e as credenciais, cria o usuário (senha com hash) ou gera o token, e responde.
3. Nas demais rotas, a API confere o header `Authorization` com `Bearer`. Se faltar, responde `401`.
4. Verifica se o token JWT é válido e não expirou. Se não for, responde `401`.
5. Valida os dados e confere se o recurso existe. Se falhar, responde `400`, `404` ou `409`.
6. Executa a operação no banco (criar, listar, buscar, ordenar, alterar ou excluir) e responde com JSON.

## Observações de segurança

- Senhas nunca são salvas em texto puro.
- `.secrets.toml`, `instance/app.db`, o ambiente virtual e `.pytest_cache/` não devem ir para o GitHub (já estão no `.gitignore`).
- Erros inesperados devolvem apenas "Erro interno do servidor"; o detalhe fica no log.
- O servidor do Flask usado aqui é de desenvolvimento, não de produção.

## Repositório

https://github.com/victorgabriel0026/LinguagemDePrograma-o-N3
