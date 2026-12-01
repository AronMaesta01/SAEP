import base64
import hashlib
import hmac
import os
import re
import secrets
import time
from datetime import datetime, timedelta
from functools import wraps

from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event, func
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()
db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    display_name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True)


class Tutor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    cpf_encrypted = db.Column(db.LargeBinary, nullable=False)
    cpf_digest = db.Column(db.String(64), unique=True, nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(160), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    pets = db.relationship("Pet", back_populates="tutor", cascade="all, delete-orphan")


class Pet(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tutor_id = db.Column(db.Integer, db.ForeignKey("tutor.id", ondelete="CASCADE"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    species = db.Column(db.String(50), nullable=False)
    breed = db.Column(db.String(80), nullable=False, default="Não informada")
    birth_date = db.Column(db.Date, nullable=True)
    tutor = db.relationship("Tutor", back_populates="pets")
    appointments = db.relationship("Appointment", back_populates="pet", cascade="all, delete-orphan")


class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    pet_id = db.Column(db.Integer, db.ForeignKey("pet.id", ondelete="CASCADE"), nullable=False)
    scheduled_at = db.Column(db.DateTime, nullable=False)
    reason = db.Column(db.String(240), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="Agendado")
    pet = db.relationship("Pet", back_populates="appointments")


def get_cipher():
    key = os.getenv("CPF_ENCRYPTION_KEY")
    if not key:
        raise RuntimeError("Defina CPF_ENCRYPTION_KEY no arquivo .env antes de iniciar o sistema.")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as error:
        raise RuntimeError("CPF_ENCRYPTION_KEY não é uma chave Fernet válida.") from error


def normalize_cpf(value):
    return re.sub(r"\D", "", value or "")


def valid_cpf(value):
    cpf = normalize_cpf(value)
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    digits = [int(digit) for digit in cpf]
    for length in (9, 10):
        total = sum(digits[index] * (length + 1 - index) for index in range(length))
        check_digit = (total * 10) % 11
        digits[length] = 0 if check_digit == 10 else check_digit
    return digits[9] == int(cpf[9]) and digits[10] == int(cpf[10])


def cpf_digest(value):
    encryption_key = base64.urlsafe_b64decode(os.environ["CPF_ENCRYPTION_KEY"].encode("ascii"))
    digest_key = hmac.new(encryption_key, b"cpf-search-hmac-key-v1", hashlib.sha256).digest()
    return hmac.new(digest_key, normalize_cpf(value).encode(), hashlib.sha256).hexdigest()


def protect_cpf(value):
    return get_cipher().encrypt(normalize_cpf(value).encode()), cpf_digest(value)


def reveal_cpf(value):
    try:
        return get_cipher().decrypt(value).decode()
    except InvalidToken:
        return ""


def mask_cpf(value):
    digits = reveal_cpf(value)
    if len(digits) != 11:
        return "CPF protegido"
    return f"***.***.{digits[6:9]}-**"


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///clinic.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=int(os.getenv("SESSION_MINUTES", "20"))),
    )
    if test_config:
        app.config.update(test_config)
    db.init_app(app)
    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:"):
        with app.app_context():
            @event.listens_for(db.engine, "connect")
            def enable_sqlite_foreign_keys(connection, _record):
                cursor = connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

    @app.before_request
    def protect_session_and_forms():
        g.current_user = None
        if "user_id" in session:
            last_seen = session.get("last_seen")
            now = time.time()
            if not last_seen or now - last_seen > app.permanent_session_lifetime.total_seconds():
                session.clear()
                flash("Sua sessão expirou. Entre novamente para continuar.", "warning")
                return redirect(url_for("login"))
            session["last_seen"] = now
            session.permanent = True
            g.current_user = db.session.get(User, session["user_id"])
            if not g.current_user or not g.current_user.active:
                session.clear()
                g.current_user = None
                return redirect(url_for("login"))
        if request.method == "POST":
            submitted = request.form.get("csrf_token", "")
            expected = session.get("csrf_token", "")
            if not expected or not hmac.compare_digest(submitted, expected):
                abort(400, description="Token de segurança inválido. Atualize a página e tente novamente.")

    @app.context_processor
    def inject_template_values():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)
        return {
            "csrf_token": session["csrf_token"],
            "current_user": g.get("current_user"),
            "current_date": datetime.now().strftime("%d/%m/%Y"),
        }

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not g.current_user:
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapped

    @app.get("/login")
    def login():
        if g.current_user:
            return redirect(url_for("dashboard"))
        return render_template("login.html")

    @app.post("/login")
    def authenticate():
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if not user or not user.active or not check_password_hash(user.password_hash, password):
            flash("Usuário ou senha inválidos.", "error")
            return redirect(url_for("login"))
        session.clear()
        session["user_id"] = user.id
        session["last_seen"] = time.time()
        session["csrf_token"] = secrets.token_urlsafe(32)
        session.permanent = True
        flash(f"Bem-vindo(a), {user.display_name}.", "success")
        return redirect(url_for("dashboard"))

    @app.post("/logout")
    @login_required
    def logout():
        session.clear()
        flash("Você saiu do sistema.", "success")
        return redirect(url_for("login"))

    @app.get("/")
    @login_required
    def dashboard():
        term = request.args.get("q", "").strip()
        tutors_query = Tutor.query.order_by(Tutor.name)
        if term:
            pattern = f"%{term}%"
            tutors = tutors_query.filter(
                db.or_(Tutor.name.ilike(pattern), Tutor.email.ilike(pattern), Tutor.phone.ilike(pattern))
            ).all()
            digits = normalize_cpf(term)
            if digits:
                found = Tutor.query.filter_by(cpf_digest=cpf_digest(digits)).first()
                if found and found not in tutors:
                    tutors.append(found)
        else:
            tutors = tutors_query.all()
        appointments = Appointment.query.join(Pet).join(Tutor).order_by(
            func.strftime("%m", Appointment.scheduled_at), Appointment.scheduled_at
        ).all()
        return render_template(
            "dashboard.html",
            tutors=tutors,
            pets=Pet.query.join(Tutor).order_by(Pet.name).all(),
            appointments=appointments,
            all_tutors=Tutor.query.order_by(Tutor.name).all(),
            query=term,
            tutor_count=Tutor.query.count(),
            pet_count=Pet.query.count(),
            appointment_count=Appointment.query.count(),
            today_count=Appointment.query.filter(func.date(Appointment.scheduled_at) == datetime.now().date()).count(),
            mask_cpf=mask_cpf,
        )

    @app.post("/tutores")
    @login_required
    def create_tutor():
        name = request.form.get("name", "").strip()
        cpf = request.form.get("cpf", "")
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip().lower()
        if not name or not phone or not email or not valid_cpf(cpf):
            flash("Preencha todos os campos e informe um CPF válido.", "error")
            return redirect(url_for("dashboard", _anchor="tutores"))
        encrypted, digest = protect_cpf(cpf)
        if Tutor.query.filter_by(cpf_digest=digest).first():
            flash("Já existe um tutor cadastrado com esse CPF.", "error")
            return redirect(url_for("dashboard", _anchor="tutores"))
        db.session.add(Tutor(name=name, cpf_encrypted=encrypted, cpf_digest=digest, phone=phone, email=email))
        db.session.commit()
        flash("Tutor cadastrado.", "success")
        return redirect(url_for("dashboard", _anchor="tutores"))

    @app.post("/tutores/<int:tutor_id>/editar")
    @login_required
    def update_tutor(tutor_id):
        tutor = db.get_or_404(Tutor, tutor_id)
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip().lower()
        cpf = request.form.get("cpf", "")
        if not name or not phone or not email or not valid_cpf(cpf):
            flash("Confira os dados e informe um CPF válido.", "error")
            return redirect(url_for("dashboard", _anchor="tutores"))
        encrypted, digest = protect_cpf(cpf)
        duplicate = Tutor.query.filter(Tutor.cpf_digest == digest, Tutor.id != tutor.id).first()
        if duplicate:
            flash("Esse CPF já pertence a outro tutor.", "error")
            return redirect(url_for("dashboard", _anchor="tutores"))
        tutor.name, tutor.phone, tutor.email = name, phone, email
        tutor.cpf_encrypted, tutor.cpf_digest = encrypted, digest
        db.session.commit()
        flash("Dados do tutor atualizados.", "success")
        return redirect(url_for("dashboard", _anchor="tutores"))

    @app.post("/pets")
    @login_required
    def create_pet():
        name = request.form.get("name", "").strip()
        tutor = db.session.get(Tutor, request.form.get("tutor_id", type=int))
        species = request.form.get("species", "").strip()
        breed = request.form.get("breed", "").strip() or "Não informada"
        birth = request.form.get("birth_date", "").strip()
        if not name or not species or not tutor:
            flash("Informe o nome, a espécie e um tutor cadastrado.", "error")
            return redirect(url_for("dashboard", _anchor="pets"))
        try:
            birth_date = datetime.strptime(birth, "%Y-%m-%d").date() if birth else None
        except ValueError:
            flash("A data de nascimento não é válida.", "error")
            return redirect(url_for("dashboard", _anchor="pets"))
        db.session.add(Pet(name=name, tutor=tutor, species=species, breed=breed, birth_date=birth_date))
        db.session.commit()
        flash("Pet cadastrado e associado ao tutor.", "success")
        return redirect(url_for("dashboard", _anchor="pets"))

    @app.post("/agendamentos")
    @login_required
    def create_appointment():
        pet = db.session.get(Pet, request.form.get("pet_id", type=int))
        reason = request.form.get("reason", "").strip()
        try:
            scheduled_at = datetime.strptime(request.form.get("scheduled_at", ""), "%Y-%m-%dT%H:%M")
        except ValueError:
            scheduled_at = None
        if not pet or not reason or not scheduled_at:
            flash("Informe um pet, motivo e data válidos para o agendamento.", "error")
            return redirect(url_for("dashboard", _anchor="agendamentos"))
        db.session.add(Appointment(pet=pet, reason=reason, scheduled_at=scheduled_at))
        db.session.commit()
        flash("Agendamento criado.", "success")
        return redirect(url_for("dashboard", _anchor="agendamentos"))

    @app.post("/agendamentos/<int:appointment_id>/data")
    @login_required
    def update_appointment_date(appointment_id):
        appointment = db.get_or_404(Appointment, appointment_id)
        try:
            appointment.scheduled_at = datetime.strptime(request.form.get("scheduled_at", ""), "%Y-%m-%dT%H:%M")
        except ValueError:
            flash("Informe uma data e horário válidos.", "error")
            return redirect(url_for("dashboard", _anchor="agendamentos"))
        db.session.commit()
        flash("Data do agendamento atualizada.", "success")
        return redirect(url_for("dashboard", _anchor="agendamentos"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")