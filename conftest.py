import os

# Configuração SOMENTE para os testes: banco em memória e chave de teste.
# Precisa vir antes do "import app", para o dynaconf ler estes valores.
# Assim os testes nunca encostam no instance/app.db de verdade.
os.environ["FLASK_SQLALCHEMY_DATABASE_URI"] = '"sqlite:///:memory:"'
os.environ["FLASK_SECRET_KEY"] = '"chave-apenas-para-testes"'
os.environ["FLASK_ALGORITHM"] = '"HS256"'

import pytest  # noqa: E402

from app import app, db  # noqa: E402


# Rota que existe só nos testes, para provocar um erro inesperado (500).
@app.route("/_teste/erro")
def _rota_com_erro():
    raise RuntimeError("falha simulada")


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.app_context():
        # trava de segurança: nunca apagar o banco real
        assert db.engine.url.database == ":memory:", \
            "Os testes devem usar o banco em memória, e não o app.db"
        db.drop_all()
        db.create_all()
    with app.test_client() as c:
        yield c
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def auth_headers(client):
    """Registra um usuário, faz login e devolve o header com o token."""
    client.post("/register", json={"username": "prof",
                                   "email": "prof@teste.com",
                                   "password": "123456"})
    resp = client.post("/login", json={"username": "prof", "password": "123456"})
    return {"Authorization": f"Bearer {resp.get_json()['token']}"}
