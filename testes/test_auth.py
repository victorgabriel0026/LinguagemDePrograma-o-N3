"""Testes do módulo de Autenticação e Segurança (JWT).

Cobre: generate_jwt, verify_jwt, o decorator exige_token e as rotas
/register e /login, conferindo o código HTTP de cada situação.
"""
import datetime

import pytest
from jose import jwt

from app import app, User, generate_jwt, verify_jwt


def _token(expira_em, chave=None):
    agora = datetime.datetime.now(datetime.timezone.utc)
    payload = {"sub": "1", "iat": agora, "exp": agora + expira_em}
    return jwt.encode(payload, chave or app.config["SECRET_KEY"],
                      algorithm=app.config["ALGORITHM"])


# ----------------------- generate_jwt / verify_jwt -----------------------
def test_gera_e_verifica_token():
    token = generate_jwt({"sub": "42"})
    payload = verify_jwt(token)
    assert payload["sub"] == "42"


def test_token_mal_formado_retorna_none():
    assert verify_jwt("isto-nao-e-um-jwt") is None


def test_token_com_chave_errada_retorna_none():
    assert verify_jwt(_token(datetime.timedelta(minutes=5), chave="outra-chave")) is None


def test_token_expirado_retorna_none():
    assert verify_jwt(_token(datetime.timedelta(minutes=-5))) is None


# ------------------------------ /register ------------------------------
def test_register_retorna_201(client):
    resp = client.post("/register", json={"username": "ana",
                                          "email": "ana@teste.com",
                                          "password": "segredo"})
    assert resp.status_code == 201
    corpo = resp.get_json()
    assert corpo["username"] == "ana"
    assert "password" not in corpo


def test_register_salva_senha_com_hash(client):
    client.post("/register", json={"username": "ana",
                                   "email": "ana@teste.com",
                                   "password": "segredo"})
    with app.app_context():
        user = User.query.filter_by(username="ana").first()
        assert user.password != "segredo"


@pytest.mark.parametrize("campo", ["username", "email", "password"])
def test_register_campo_faltando_retorna_400(client, campo):
    dados = {"username": "ana", "email": "ana@teste.com", "password": "segredo"}
    del dados[campo]
    resp = client.post("/register", json=dados)
    assert resp.status_code == 400
    assert campo in resp.get_json()["message"]


def test_register_duplicado_retorna_409(client):
    dados = {"username": "ana", "email": "ana@teste.com", "password": "segredo"}
    assert client.post("/register", json=dados).status_code == 201
    assert client.post("/register", json=dados).status_code == 409


# ------------------------------- /login --------------------------------
def test_login_correto_retorna_200_e_token(client):
    client.post("/register", json={"username": "ana",
                                   "email": "ana@teste.com",
                                   "password": "segredo"})
    resp = client.post("/login", json={"username": "ana", "password": "segredo"})
    assert resp.status_code == 200
    corpo = resp.get_json()
    assert verify_jwt(corpo["token"]) is not None
    assert corpo["user"]["username"] == "ana"


def test_login_senha_errada_retorna_422(client):
    client.post("/register", json={"username": "ana",
                                   "email": "ana@teste.com",
                                   "password": "segredo"})
    resp = client.post("/login", json={"username": "ana", "password": "errada"})
    assert resp.status_code == 422


def test_login_usuario_inexistente_retorna_422(client):
    resp = client.post("/login", json={"username": "ninguem", "password": "x"})
    assert resp.status_code == 422


def test_login_sem_campos_retorna_400(client):
    resp = client.post("/login", json={"username": "ana"})
    assert resp.status_code == 400


# --------------------------- exige_token (401) ---------------------------
ROTAS_PROTEGIDAS = [
    ("get", "/users"),
    ("get", "/users/1"),
    ("put", "/users/1"),
    ("delete", "/users/1"),
    ("post", "/alunos"),
    ("get", "/alunos"),
    ("get", "/alunos/1"),
    ("put", "/alunos/1"),
    ("delete", "/alunos/1"),
]


@pytest.mark.parametrize("metodo,url", ROTAS_PROTEGIDAS)
def test_rota_protegida_sem_token_retorna_401(client, metodo, url):
    resp = getattr(client, metodo)(url)
    assert resp.status_code == 401
    assert resp.get_json()["message"] == "Token is missing"


def test_header_sem_bearer_retorna_401(client):
    resp = client.get("/users", headers={"Authorization": "abc123"})
    assert resp.status_code == 401
    assert resp.get_json()["message"] == "Token is invalid"


def test_token_invalido_retorna_401(client):
    resp = client.get("/users", headers={"Authorization": "Bearer lixo"})
    assert resp.status_code == 401


def test_token_expirado_retorna_401(client):
    token = _token(datetime.timedelta(minutes=-5))
    resp = client.get("/users", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


def test_token_valido_retorna_200(client, auth_headers):
    resp = client.get("/users", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.get_json(), list)


# ------------------------------ /users ---------------------------------
def test_usuario_inexistente_retorna_404(client, auth_headers):
    resp = client.get("/users/999", headers=auth_headers)
    assert resp.status_code == 404


def test_atualizar_usuario_sem_dados_retorna_400(client, auth_headers):
    resp = client.put("/users/1", json={}, headers=auth_headers)
    assert resp.status_code == 400


def test_atualizar_username_retorna_200(client, auth_headers):
    resp = client.put("/users/1", json={"username": "novo"}, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.get_json()["username"] == "novo"


def test_atualizar_para_username_existente_retorna_409(client, auth_headers):
    client.post("/register", json={"username": "outro",
                                   "email": "outro@teste.com",
                                   "password": "123456"})
    resp = client.put("/users/1", json={"username": "outro"}, headers=auth_headers)
    assert resp.status_code == 409
