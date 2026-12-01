import os
import re
import time
import unittest
from datetime import datetime, timedelta

from cryptography.fernet import Fernet

os.environ.setdefault("CPF_ENCRYPTION_KEY", Fernet.generate_key().decode("ascii"))
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")

from app import Appointment, Pet, Tutor, User, create_app, db, protect_cpf
from werkzeug.security import generate_password_hash


class ClinicAppTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test-secret-key-that-is-long-enough",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "PERMANENT_SESSION_LIFETIME": timedelta(minutes=20),
        })
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()
            db.session.add(User(
                username="equipe",
                display_name="Equipe Teste",
                password_hash=generate_password_hash("Senha@123"),
            ))
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def csrf_token(self):
        with self.client.session_transaction() as browser_session:
            token = browser_session.get("csrf_token")
        if not token:
            page = self.client.get("/login").get_data(as_text=True)
            token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        return token

    def login(self):
        token = self.csrf_token()
        return self.client.post("/login", data={
            "csrf_token": token,
            "username": "equipe",
            "password": "Senha@123",
        })

    def test_invalid_login_is_rejected(self):
        token = self.csrf_token()
        response = self.client.post("/login", data={
            "csrf_token": token,
            "username": "equipe",
            "password": "incorreta",
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Usuário ou senha inválidos", response.get_data(as_text=True))

    def test_session_expires_after_inactivity(self):
        self.login()
        with self.client.session_transaction() as browser_session:
            browser_session["last_seen"] = time.time() - 21 * 60
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/login")

    def test_cpf_is_encrypted_and_searchable_by_exact_value(self):
        self.login()
        token = self.csrf_token()
        response = self.client.post("/tutores", data={
            "csrf_token": token,
            "name": "Joana Silva",
            "cpf": "529.982.247-25",
            "phone": "11999990000",
            "email": "joana@example.test",
        })
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            tutor = Tutor.query.one()
            tutor_id = tutor.id
            self.assertNotIn(b"52998224725", tutor.cpf_encrypted)
            self.assertEqual(len(tutor.cpf_digest), 64)
        result = self.client.get("/?q=529.982.247-25")
        self.assertIn("Joana Silva", result.get_data(as_text=True))
        response = self.client.post(f"/tutores/{tutor_id}/editar", data={
            "csrf_token": self.csrf_token(),
            "name": "Joana Silva Atualizada",
            "cpf": "529.982.247-25",
            "phone": "11988887777",
            "email": "joana.nova@example.test",
        })
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(db.session.get(Tutor, tutor_id).name, "Joana Silva Atualizada")

    def test_pet_must_have_tutor_and_appointment_date_can_change(self):
        self.login()
        token = self.csrf_token()
        missing_tutor = self.client.post("/pets", data={
            "csrf_token": token,
            "name": "Mel",
            "species": "Cão",
            "tutor_id": "999",
        })
        self.assertEqual(missing_tutor.status_code, 302)
        with self.app.app_context():
            encrypted, digest = protect_cpf("529.982.247-25")
            tutor = Tutor(name="Joana Silva", cpf_encrypted=encrypted, cpf_digest=digest, phone="11999990000", email="joana@example.test")
            db.session.add(tutor)
            db.session.commit()
            tutor_id = tutor.id
        created_pet = self.client.post("/pets", data={
            "csrf_token": self.csrf_token(),
            "name": "Mel",
            "species": "Cão",
            "tutor_id": str(tutor_id),
        })
        self.assertEqual(created_pet.status_code, 302)
        with self.app.app_context():
            pet = Pet.query.one()
            pet_id = pet.id
            self.assertEqual(pet.tutor.name, "Joana Silva")
        created_appointment = self.client.post("/agendamentos", data={
            "csrf_token": self.csrf_token(),
            "pet_id": str(pet_id),
            "scheduled_at": "2026-12-04T09:00",
            "reason": "Consulta",
        })
        self.assertEqual(created_appointment.status_code, 302)
        with self.app.app_context():
            appointment_id = Appointment.query.one().id
        response = self.client.post(f"/agendamentos/{appointment_id}/data", data={
            "csrf_token": self.csrf_token(),
            "scheduled_at": "2026-12-10T11:30",
        })
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            updated = db.session.get(Appointment, appointment_id)
            self.assertEqual(updated.scheduled_at, datetime(2026, 12, 10, 11, 30))
            self.assertEqual(updated.pet.tutor.name, "Joana Silva")
            self.assertEqual(db.session.get(Pet, pet_id).tutor_id, updated.pet.tutor_id)


if __name__ == "__main__":
    unittest.main()