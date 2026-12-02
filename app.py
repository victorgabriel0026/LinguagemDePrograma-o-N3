import datetime
from functools import wraps

import dynaconf
import jose
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from jose import jwt
from sqlalchemy.exc import IntegrityError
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
        print(e)
        return None


def exige_token(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        authorization = request.headers.get("Authorization")
        if authorization is None:
            return jsonify({"message": "Token is missing"}), 401
        if not authorization.startswith("Bearer "):
            return jsonify({"message": "Token is invalid"}), 401
        token = authorization.split(" ")[1]
        payload = verify_jwt(token)
        if payload is None:
            return jsonify({"message": "Token is invalid"}), 401
        return f(*args, **kwargs)
    return wrapper


# --------------------------- AUXILIARES --------------------------
def aluno_json(a):
    return {"id": a.id, "nome": a.nome, "idade": a.idade, "curso": a.curso,
            "ra": a.ra, "cpf": a.cpf, "email": a.email}


def user_json(u):
    return {"id": u.id, "username": u.username, "email": u.email}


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


# --------------------------- AUTENTICAÇÃO ------------------------
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    for campo in ("username", "email", "password"):
        if not data.get(campo):
            return jsonify({"message": f"Campo obrigatório: {campo}"}), 400
    novo = User(username=data["username"],
                email=data["email"],
                password=generate_password_hash(data["password"]))
    db.session.add(novo)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "username ou email já cadastrado"}), 409
    return jsonify(user_json(novo)), 201


@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    if not data.get("username") or not data.get("password"):
        return jsonify({"message": "username e password são obrigatórios"}), 400
    user = User.query.filter_by(username=data["username"]).first()
    if user and check_password_hash(user.password, data["password"]):
        agora = datetime.datetime.now(datetime.timezone.utc)
        payload = {
            "exp": agora + datetime.timedelta(minutes=30),
            "iat": agora,
            "sub": str(user.id),
        }
        return jsonify({"token": generate_jwt(payload), "user": user_json(user)}), 200
    return jsonify({"message": "Invalid username or password"}), 422


# ------------------------------ USERS ----------------------------
@app.route("/users", methods=["GET"])
@exige_token
def list_users():
    return jsonify([user_json(u) for u in User.query.all()]), 200


@app.route("/users/<int:user_id>", methods=["GET"])
@exige_token
def get_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"message": "Usuário não encontrado"}), 404
    return jsonify(user_json(user)), 200


@app.route("/users/<int:user_id>", methods=["PUT"])
@exige_token
def update_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"message": "Usuário não encontrado"}), 404
    data = request.get_json(silent=True) or {}
    if not data.get("username") and not data.get("password"):
        return jsonify({"message": "Envie username e/ou password"}), 400
    if data.get("username"):
        user.username = data["username"]
    if data.get("password"):
        user.password = generate_password_hash(data["password"])
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "username já cadastrado"}), 409
    return jsonify(user_json(user)), 200


@app.route("/users/<int:user_id>", methods=["DELETE"])
@exige_token
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"message": "Usuário não encontrado"}), 404
    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": "Usuário deletado com sucesso"}), 200


# ------------------------------ ALUNOS ---------------------------
@app.route("/alunos", methods=["POST"])
@exige_token
def criar_aluno():
    data = request.get_json(silent=True)
    erro = validar_aluno(data)
    if erro:
        return jsonify({"message": erro}), 400
    aluno = Aluno(nome=data["nome"], idade=data["idade"], curso=data["curso"],
                  ra=str(data["ra"]), cpf=str(data["cpf"]),
                  email=data.get("email"))
    db.session.add(aluno)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "ra ou cpf já cadastrado"}), 409
    return jsonify(aluno_json(aluno)), 201


@app.route("/alunos", methods=["GET"])
@exige_token
def listar_alunos():
    busca = request.args.get("busca")
    ordem = request.args.get("ordem")
    query = Aluno.query
    if busca:
        termo = f"%{busca}%"
        query = query.filter(db.or_(Aluno.nome.ilike(termo), Aluno.curso.ilike(termo)))
    if ordem == "nome":
        query = query.order_by(db.func.lower(Aluno.nome))
    elif ordem == "idade":
        query = query.order_by(Aluno.idade)
    elif ordem:
        return jsonify({"message": "ordem deve ser 'nome' ou 'idade'"}), 400
    return jsonify([aluno_json(a) for a in query.all()]), 200


@app.route("/alunos/<int:aluno_id>", methods=["GET"])
@exige_token
def ver_aluno(aluno_id):
    aluno = db.session.get(Aluno, aluno_id)
    if not aluno:
        return jsonify({"message": "Aluno não encontrado"}), 404
    return jsonify(aluno_json(aluno)), 200


@app.route("/alunos/<int:aluno_id>", methods=["PUT"])
@exige_token
def alterar_aluno(aluno_id):
    aluno = db.session.get(Aluno, aluno_id)
    if not aluno:
        return jsonify({"message": "Aluno não encontrado"}), 404
    data = request.get_json(silent=True)
    erro = validar_aluno(data)
    if erro:
        return jsonify({"message": erro}), 400
    aluno.nome = data["nome"]
    aluno.idade = data["idade"]
    aluno.curso = data["curso"]
    aluno.ra = str(data["ra"])
    aluno.cpf = str(data["cpf"])
    aluno.email = data.get("email")
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "ra ou cpf já cadastrado"}), 409
    return jsonify(aluno_json(aluno)), 200


@app.route("/alunos/<int:aluno_id>", methods=["DELETE"])
@exige_token
def excluir_aluno(aluno_id):
    aluno = db.session.get(Aluno, aluno_id)
    if not aluno:
        return jsonify({"message": "Aluno não encontrado"}), 404
    db.session.delete(aluno)
    db.session.commit()
    return jsonify({"message": "Aluno deletado com sucesso"}), 200