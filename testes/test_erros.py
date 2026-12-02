"""Testes do tratamento de exceções: cada erro vira JSON com o código HTTP certo."""


def test_rota_inexistente_retorna_404_em_json(client):
    resp = client.get("/rota-que-nao-existe")
    assert resp.status_code == 404
    assert resp.is_json
    assert "message" in resp.get_json()


def test_id_que_nao_e_inteiro_retorna_404(client, auth_headers):
    resp = client.get("/alunos/abc", headers=auth_headers)
    assert resp.status_code == 404


def test_metodo_nao_permitido_retorna_405_em_json(client):
    resp = client.delete("/login")
    assert resp.status_code == 405
    assert resp.is_json


def test_json_malformado_retorna_400(client):
    resp = client.post("/register", data="{isto nao e json",
                       content_type="application/json")
    assert resp.status_code == 400
    assert resp.is_json


def test_erro_inesperado_retorna_500_sem_vazar_detalhes(client):
    resp = client.get("/_teste/erro")
    assert resp.status_code == 500
    assert resp.is_json
    corpo = resp.get_json()
    assert corpo["message"] == "Erro interno do servidor"
    assert "falha simulada" not in resp.get_data(as_text=True)


def test_erro_de_integridade_retorna_409_e_banco_continua_usavel(client, auth_headers):
    dados = {"username": "prof", "email": "prof@teste.com", "password": "123456"}
    # "prof" já existe (criado pela fixture auth_headers)
    assert client.post("/register", json=dados).status_code == 409
    # após o rollback, o banco continua respondendo normalmente
    assert client.get("/users", headers=auth_headers).status_code == 200
