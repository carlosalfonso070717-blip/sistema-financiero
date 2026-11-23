"""Prepara las personas de la Unidad III · Actividad 3 (matriz de roles y permisos).

Uso, desde la raíz del proyecto, después de preparar_balances.py:
    python scripts/preparar_matriz.py --password UNA_CLAVE_DE_LABORATORIO

En "Balances Empresa A" agrega, si no existen, a un contador, dos capturistas
(María y José) y una persona en Consulta (Pedro). No duplica a nadie y no cambia
la matriz. La contraseña no se guarda en ningún archivo.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import Company, CompanyUser, User  # noqa: E402
from app.services import role_service, user_service  # noqa: E402

EMPRESA = "Balances Empresa A"
PERSONAS = [
    ("Luis Contador", "contador@balances-a.com", "CONTADOR"),
    ("María Capturista", "maria@balances-a.com", "CAPTURISTA"),
    ("José Capturista", "jose@balances-a.com", "CAPTURISTA"),
    ("Pedro Consulta", "pedro@balances-a.com", "CONSULTA"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--password", required=True, help="Contraseña de laboratorio")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        empresa = db.scalars(select(Company).where(Company.name == EMPRESA)).first()
        if empresa is None:
            sys.exit(f"No existe '{EMPRESA}'. Corre primero scripts/preparar_balances.py.")
        admin = db.scalars(select(CompanyUser).where(
            CompanyUser.company_id == empresa.id, CompanyUser.is_admin.is_(True))).first()

        for nombre, correo, rol in PERSONAS:
            if db.scalars(select(User).where(User.email == correo)).first():
                print(f"= {correo}: ya existía, no se duplica.")
                continue
            membresia = user_service.create_company_user(
                db, actor_company_user_id=admin.id, company_id=empresa.id,
                name=nombre, email=correo, password=args.password,
            )
            if rol != "CONSULTA":  # createCompanyUser ya deja CONSULTA
                role_service.assign_role(
                    db, actor_company_user_id=admin.id, company_user_id=membresia.id,
                    role_id=role_service.get_role_by_code_or_fail(db, rol).id,
                )
            print(f"+ {correo}: creado como {rol}.")

    print("\nUsuarios de la actividad (todos con la contraseña que indicaste):")
    print("  admin@balances-a.com     ADMINISTRADOR  edita la matriz y asigna puestos")
    for nombre, correo, rol in PERSONAS:
        print(f"  {correo:24} {rol}")


if __name__ == "__main__":
    main()
