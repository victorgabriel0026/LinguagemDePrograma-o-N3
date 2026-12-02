import datetime
from functools import wraps

import dynaconf
import jose
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from jose import jwt
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
db = SQLAlchemy()
settings = dynaconf.FlaskDynaconf(
    app,
    settings_files=["settings.toml", ".secrets.toml"],
)
db.init_app(app)


# ---------------------------- MODELS ----------------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)


class Aluno(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(80), nullable=False)
    idade = db.Column(db.Integer, nullable=False)
    curso = db.Column(db.String(120), nullable=False)
    ra = db.Column(db.String(7), unique=True, nullable=False)
    cpf = db.Column(db.String(11), unique=True, nullable=False)
    email = db.Column(db.String(120), nullable=True)


with app.app_context():
    db.create_all()


# ------------------- TRATAMENTO DE EXCEÇÕES (HTTP) ---------------
class ApiError(Exception):
    """Erro de negócio que vira uma resposta JSON com o código HTTP indicado."""

    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


@app.errorhandler(ApiError)
def tratar_api_error(e):
    # 400, 401, 404, 409, 422...: erros previstos pela própria API
    return jsonify({"message": e.message}), e.status_code


@app.errorhandler(IntegrityError)
def tratar_integridade(e):
    # 409 Conflict: violação de campo único (username, email, ra, cpf)
    db.session.rollback()
    return jsonify({"message": "Registro duplicado: valor já cadastrado"}), 409


@app.errorhandler(HTTPException)
def tratar_http(e):
    # 404 (rota inexistente), 405 (método não permitido), 415 etc.
    # Devolve JSON no lugar da página HTML padrão do Flask.
    return jsonify({"message": e.description}), e.code


@app.errorhandler(Exception)
def tratar_inesperado(e):
    # 500 Internal Server Error: qualquer erro não previsto.
    # Não expõe detalhes internos ao cliente.
    db.session.rollback()
    app.logger.exception("Erro inesperado")
    return jsonify({"message": "Erro interno do servidor"}), 500


# ------------------------------ JWT -----------------------------
def generate_jwt(payload):
    return jwt.encode(payload,
                      app.config["SECRET_KEY"],
                      algorithm=app.config["ALGORITHM"])


def verify_jwt(token):
    try:
        return jwt.decode(token,
                          app.config["SECRET_KEY"],
                          algorithms=[app.config["ALGORITHM"]])
    except jose.exceptions.JWTError as e:
        # inclui assinatura inválida, token mal formado e token expirado
        print(e)
        return None


def exige_token(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        authorization = request.headers.get("Authorization")
        if authorization is None:
            raise ApiError(401, "Token is missing")
        if not authorization.startswith("Bearer "):
            raise ApiError(401, "Token is invalid")
        token = authorization.split(" ")[1]
        if verify_jwt(token) is None:
            raise ApiError(401, "Token is invalid")
        return f(*args, **kwargs)
    return wrapper


# --------------------------- AUXILIARES --------------------------
def aluno_json(a):
    return {"id": a.id, "nome": a.nome, "idade": a.idade, "curso": a.curso,
            "ra": a.ra, "cpf": a.cpf, "email": a.email}


def user_json(u):
    return {"id": u.id, "username": u.username, "email": u.email}


def buscar_ou_404(model, obj_id, nome):
    obj = db.session.get(model, obj_id)
    if obj is None:
        raise ApiError(404, f"{nome} não encontrado")
    return obj


def validar_aluno(data):
    """Devolve mensagem de erro (str) ou None se estiver tudo certo."""
    if not data:
        return "Corpo JSON ausente"
    for campo in ("nome", "idade", "curso", "ra", "cpf"):
        if data.get(campo) in (None, ""):
            return f"Campo obrigatório: {campo}"
    if not isinstance(data["idade"], int) or isinstance(data["idade"], bool) or data["idade"] <= 0:
        return "idade deve ser um número inteiro positivo"
    if len(str(data["ra"])) > 7:
        return "ra deve ter no máximo 7 caracteres"
    cpf = str(data["cpf"])
    if len(cpf) != 11 or not cpf.isdigit():
        return "cpf deve ter exatamente 11 dígitos"
    return None


def exigir_aluno_valido(data):
    erro = validar_aluno(data)
    if erro:
        raise ApiError(400, erro)


# --------------------------- AUTENTICAÇÃO ------------------------
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    for campo in ("username", "email", "password"):
        if not data.get(campo):
            raise ApiError(400, f"Campo obrigatório: {campo}")
    novo = User(username=data["username"],
                email=data["email"],
                password=generate_password_hash(data["password"]))
    db.session.add(novo)
    db.session.commit()  # IntegrityError -> handler devolve 409
    return jsonify(user_json(novo)), 201


@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    if not data.get("username") or not data.get("password"):
        raise ApiError(400, "username e password são obrigatórios")
    user = User.query.filter_by(username=data["username"]).first()
    if not user or not check_password_hash(user.password, data["password"]):
        raise ApiError(422, "Invalid username or password")
    agora = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "exp": agora + datetime.timedelta(minutes=30),
        "iat": agora,
        "sub": str(user.id),
    }
    return jsonify({"token": generate_jwt(payload), "user": user_json(user)}), 200


# ------------------------------ USERS ----------------------------
@app.route("/users", methods=["GET"])
@exige_token
def list_users():
    return jsonify([user_json(u) for u in User.query.all()]), 200


@app.route("/users/<int:user_id>", methods=["GET"])
@exige_token
def get_user(user_id):
    return jsonify(user_json(buscar_ou_404(User, user_id, "Usuário"))), 200


@app.route("/users/<int:user_id>", methods=["PUT"])
@exige_token
def update_user(user_id):
    user = buscar_ou_404(User, user_id, "Usuário")
    data = request.get_json(silent=True) or {}
    if not data.get("username") and not data.get("password"):
        raise ApiError(400, "Envie username e/ou password")
    if data.get("username"):
        user.username = data["username"]
    if data.get("password"):
        user.password = generate_password_hash(data["password"])
    db.session.commit()  # IntegrityError -> 409
    return jsonify(user_json(user)), 200


@app.route("/users/<int:user_id>", methods=["DELETE"])
@exige_token
def delete_user(user_id):
    user = buscar_ou_404(User, user_id, "Usuário")
    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": "Usuário deletado com sucesso"}), 200


# ------------------------------ ALUNOS ---------------------------
@app.route("/alunos", methods=["POST"])
@exige_token
def criar_aluno():
    data = request.get_json(silent=True)
    exigir_aluno_valido(data)
    aluno = Aluno(nome=data["nome"], idade=data["idade"], curso=data["curso"],
                  ra=str(data["ra"]), cpf=str(data["cpf"]),
                  email=data.get("email"))
    db.session.add(aluno)
    db.session.commit()  # IntegrityError -> 409
    return jsonify(aluno_json(aluno)), 201


@app.route("/alunos", methods=["GET"])
@exige_token
def listar_alunos():
    busca = request.args.get("busca")
    ordem = request.args.get("ordem")
    if ordem and ordem not in ("nome", "idade"):
        raise ApiError(400, "ordem deve ser 'nome' ou 'idade'")
    query = Aluno.query
    if busca:
        termo = f"%{busca}%"
        query = query.filter(db.or_(Aluno.nome.ilike(termo), Aluno.curso.ilike(termo)))
    if ordem == "nome":
        query = query.order_by(db.func.lower(Aluno.nome))
    elif ordem == "idade":
        query = query.order_by(Aluno.idade)
    return jsonify([aluno_json(a) for a in query.all()]), 200


@app.route("/alunos/<int:aluno_id>", methods=["GET"])
@exige_token
def ver_aluno(aluno_id):
    return jsonify(aluno_json(buscar_ou_404(Aluno, aluno_id, "Aluno"))), 200


@app.route("/alunos/<int:aluno_id>", methods=["PUT"])
@exige_token
def alterar_aluno(aluno_id):
    aluno = buscar_ou_404(Aluno, aluno_id, "Aluno")
    data = request.get_json(silent=True)
    exigir_aluno_valido(data)
    aluno.nome = data["nome"]
    aluno.idade = data["idade"]
    aluno.curso = data["curso"]
    aluno.ra = str(data["ra"])
    aluno.cpf = str(data["cpf"])
    aluno.email = data.get("email")
    db.session.commit()  # IntegrityError -> 409
    return jsonify(aluno_json(aluno)), 200


@app.route("/alunos/<int:aluno_id>", methods=["DELETE"])
@exige_token
def excluir_aluno(aluno_id):
    aluno = buscar_ou_404(Aluno, aluno_id, "Aluno")
    db.session.delete(aluno)
    db.session.commit()
    return jsonify({"message": "Aluno deletado com sucesso"}), 200
