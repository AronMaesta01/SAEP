from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from app import Appointment, Pet, Tutor, User, app, db, protect_cpf


def initialize_database():
    with app.app_context():
        db.drop_all()
        db.create_all()

        users = [
            User(username="admin", display_name="Marina Costa", password_hash=generate_password_hash("Clinica@123")),
            User(username="recepcao", display_name="Rafael Lima", password_hash=generate_password_hash("Clinica@123")),
            User(username="veterinaria", display_name="Dra. Ana Souza", password_hash=generate_password_hash("Clinica@123")),
        ]
        tutor_data = [
            ("Camila Nogueira", "529.982.247-25", "(11) 99912-3456", "camila@email.test"),
            ("Bruno Almeida", "111.444.777-35", "(11) 99876-5432", "bruno@email.test"),
            ("Lia Fernandes", "935.411.347-80", "(11) 99765-4321", "lia@email.test"),
        ]
        tutors = []
        for name, cpf, phone, email in tutor_data:
            encrypted, digest = protect_cpf(cpf)
            tutors.append(Tutor(name=name, cpf_encrypted=encrypted, cpf_digest=digest, phone=phone, email=email))
        pets = [
            Pet(name="Pipoca", species="Cão", breed="Shih-tzu", tutor=tutors[0]),
            Pet(name="Nina", species="Gato", breed="Siamês", tutor=tutors[1]),
            Pet(name="Tico", species="Cão", breed="SRD", tutor=tutors[2]),
        ]
        appointments = [
            Appointment(pet=pets[0], scheduled_at=datetime.now().replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=1), reason="Consulta de rotina"),
            Appointment(pet=pets[1], scheduled_at=datetime.now().replace(hour=10, minute=30, second=0, microsecond=0) + timedelta(days=5), reason="Vacinação"),
            Appointment(pet=pets[2], scheduled_at=datetime.now().replace(hour=14, minute=0, second=0, microsecond=0) + timedelta(days=12), reason="Retorno"),
        ]
        db.session.add_all(users + tutors + pets + appointments)
        db.session.commit()
        print("Banco criado com 3 usuários, 3 tutores, 3 pets e 3 agendamentos.")
        print("Acesso de demonstração: admin / Clinica@123")


if __name__ == "__main__":
    initialize_database()