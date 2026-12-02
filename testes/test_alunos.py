"""Testes do módulo de Alunos (validação, CRUD, busca e ordenação)."""
import pytest

from app import validar_aluno

ALUNO_OK = {"nome": "Pedro", "idade": 22, "curso": "Educação Física",
            "ra": "1234567", "cpf": "12345678901", "email": "pedro@teste.com"}


def criar(client, headers, **alterar):
    dados = {**ALUNO_OK, **alterar}
    return client.post("/alunos", json=dados, headers=headers)


# ----------------------- validar_aluno (unitário) -----------------------
def test_validar_aluno_correto_retorna_none():
    assert validar_aluno(ALUNO_OK) is None


@pytest.mark.parametrize("corpo", [None, {}])
def test_validar_aluno_sem_corpo(corpo):
    assert validar_aluno(corpo) == "Corpo JSON ausente"


@pytest.mark.parametrize("campo", ["nome", "idade", "curso", "ra", "cpf"])
def test_validar_aluno_campo_obrigatorio(campo):
    dados = {**ALUNO_OK}
    del dados[campo]
    assert campo in validar_aluno(dados)


@pytest.mark.parametrize("idade", ["22", 0, -3, True, 22.5])
def test_validar_aluno_idade_invalida(idade):
    assert "idade" in validar_aluno({**ALUNO_OK, "idade": idade})


def test_validar_aluno_ra_grande_demais():
    assert "ra" in validar_aluno({**ALUNO_OK, "ra": "12345678"})


@pytest.mark.parametrize("cpf", ["123", "123456789012", "1234567890a"])
def test_validar_aluno_cpf_invalido(cpf):
    assert "cpf" in validar_aluno({**ALUNO_OK, "cpf": cpf})


# --------------------------- POST /alunos ---------------------------
def test_criar_aluno_retorna_201(client, auth_headers):
    resp = criar(client, auth_headers)
    assert resp.status_code == 201
    corpo = resp.get_json()
    assert corpo["id"] == 1
    assert corpo["nome"] == "Pedro"


def test_criar_aluno_invalido_retorna_400(client, auth_headers):
    resp = criar(client, auth_headers, idade="vinte")
    assert resp.status_code == 400


def test_criar_aluno_sem_corpo_retorna_400(client, auth_headers):
    resp = client.post("/alunos", headers=auth_headers)
    assert resp.status_code == 400


def test_criar_aluno_ra_duplicado_retorna_409(client, auth_headers):
    criar(client, auth_headers)
    resp = criar(client, auth_headers, cpf="98765432100")
    assert resp.status_code == 409


def test_criar_aluno_cpf_duplicado_retorna_409(client, auth_headers):
    criar(client, auth_headers)
    resp = criar(client, auth_headers, ra="7654321")
    assert resp.status_code == 409


# ------------------ GET /alunos (listar, busca, ordem) ------------------
@pytest.fixture
def tres_alunos(client, auth_headers):
    criar(client, auth_headers, nome="Pedro", idade=22, curso="Educação Física",
          ra="1000001", cpf="11111111111")
    criar(client, auth_headers, nome="ana", idade=30, curso="ADS",
          ra="1000002", cpf="22222222222")
    criar(client, auth_headers, nome="Maria", idade=20, curso="Fisioterapia",
          ra="1000003", cpf="33333333333")


def test_listar_sem_alunos_retorna_lista_vazia(client, auth_headers):
    resp = client.get("/alunos", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_listar_todos(client, auth_headers, tres_alunos):
    resp = client.get("/alunos", headers=auth_headers)
    assert len(resp.get_json()) == 3


def test_busca_por_curso_ignora_maiusculas(client, auth_headers, tres_alunos):
    resp = client.get("/alunos?busca=FISIO", headers=auth_headers)
    nomes = [a["nome"] for a in resp.get_json()]
    assert nomes == ["Maria"]


def test_busca_por_nome_parcial(client, auth_headers, tres_alunos):
    resp = client.get("/alunos?busca=ped", headers=auth_headers)
    nomes = [a["nome"] for a in resp.get_json()]
    assert nomes == ["Pedro"]


def test_busca_sem_resultado_retorna_lista_vazia(client, auth_headers, tres_alunos):
    resp = client.get("/alunos?busca=zzz", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_ordem_por_nome(client, auth_headers, tres_alunos):
    resp = client.get("/alunos?ordem=nome", headers=auth_headers)
    assert [a["nome"] for a in resp.get_json()] == ["ana", "Maria", "Pedro"]


def test_ordem_por_idade(client, auth_headers, tres_alunos):
    resp = client.get("/alunos?ordem=idade", headers=auth_headers)
    assert [a["idade"] for a in resp.get_json()] == [20, 22, 30]


def test_ordem_invalida_retorna_400(client, auth_headers, tres_alunos):
    resp = client.get("/alunos?ordem=curso", headers=auth_headers)
    assert resp.status_code == 400


# --------------------- GET / PUT / DELETE por id ---------------------
def test_ver_aluno_retorna_200(client, auth_headers):
    criar(client, auth_headers)
    resp = client.get("/alunos/1", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.get_json()["ra"] == "1234567"


def test_ver_aluno_inexistente_retorna_404(client, auth_headers):
    assert client.get("/alunos/999", headers=auth_headers).status_code == 404


def test_alterar_aluno_retorna_200(client, auth_headers):
    criar(client, auth_headers)
    resp = client.put("/alunos/1", json={**ALUNO_OK, "idade": 23},
                      headers=auth_headers)
    assert resp.status_code == 200
    assert resp.get_json()["idade"] == 23


def test_alterar_aluno_inexistente_retorna_404(client, auth_headers):
    resp = client.put("/alunos/999", json=ALUNO_OK, headers=auth_headers)
    assert resp.status_code == 404


def test_alterar_aluno_com_dados_invalidos_retorna_400(client, auth_headers):
    criar(client, auth_headers)
    resp = client.put("/alunos/1", json={**ALUNO_OK, "cpf": "123"},
                      headers=auth_headers)
    assert resp.status_code == 400


def test_alterar_para_ra_de_outro_aluno_retorna_409(client, auth_headers):
    criar(client, auth_headers)
    criar(client, auth_headers, ra="7654321", cpf="98765432100")
    resp = client.put("/alunos/2", json={**ALUNO_OK, "cpf": "98765432100"},
                      headers=auth_headers)
    assert resp.status_code == 409


def test_excluir_aluno_retorna_200_e_depois_404(client, auth_headers):
    criar(client, auth_headers)
    assert client.delete("/alunos/1", headers=auth_headers).status_code == 200
    assert client.get("/alunos/1", headers=auth_headers).status_code == 404


def test_excluir_aluno_inexistente_retorna_404(client, auth_headers):
    assert client.delete("/alunos/999", headers=auth_headers).status_code == 404
