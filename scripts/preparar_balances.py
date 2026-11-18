"""Prepara los datos de prueba de la actividad 7 en la base del proyecto.

Uso, desde la raíz del proyecto y con el servidor detenido o encendido:
    python scripts/preparar_balances.py --password UNA_CLAVE_DE_LABORATORIO

Crea (una sola vez) cinco empresas de prueba con sus administradores, cuentas,
conceptos y movimientos, y escribe en variables/balances/ los JSON con los id
reales para usarlos en GraphiQL. Si los datos ya existen, no duplica nada: solo
vuelve a escribir los JSON. La contraseña no se guarda en ningún archivo.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import Account, Company, Concept, Permission, Role, Transaction  # noqa: E402
from app.services import (  # noqa: E402
    account_service,
    company_service,
    concept_service,
    role_service,
    transaction_service,
    user_service,
)

DESTINO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "variables", "balances")


def utc(d, h=12, mi=0, s=0):
    return datetime(2026, 10, d, h, mi, s, tzinfo=timezone.utc)


# Cada empresa: (nombre, correo del admin, cuentas, conceptos, movimientos, usuarios extra)
# conceptos: nombre -> (tipo, [cuentas a las que se asigna])
# movimientos: (cuenta, concepto, tipo, monto, fecha, descripción)
EMPRESAS = {
    "A": dict(
        nombre="Balances Empresa A",
        correo="admin@balances-a.com",
        cuentas=["Banco", "Caja", "Ahorro"],
        conceptos={
            "Ingreso de apertura": ("INCOME", ["Banco"]),
            "Cobro de servicios": ("INCOME", ["Banco"]),
            "Pago de renta": ("EXPENSE", ["Banco"]),
            "Compra de materiales": ("EXPENSE", ["Banco"]),
            "Venta de contado": ("INCOME", ["Caja"]),
            "Pago de insumos": ("EXPENSE", ["Caja"]),
            "Otros ingresos": ("INCOME", []),  # sin asignar: se usa en B09
        },
        movimientos=[
            ("Banco", "Ingreso de apertura", "INCOME", "1000.00", utc(25), "Ingreso de apertura anterior al período"),
            ("Banco", "Cobro de servicios", "INCOME", "3000.00", utc(26), "Cobro de servicios"),
            ("Banco", "Pago de renta", "EXPENSE", "1200.00", utc(27), "Pago de renta"),
            ("Banco", "Compra de materiales", "EXPENSE", "1000.00", utc(28), "Compra de materiales"),
            ("Caja", "Venta de contado", "INCOME", "500.00", utc(26), "Venta de contado"),
            ("Caja", "Pago de insumos", "EXPENSE", "700.00", utc(29), "Pago de insumos"),
        ],
        consulta="consulta@balances-a.com",  # usuario con rol CONSULTA (B13 y B14)
    ),
    "B": dict(
        nombre="Balances Empresa B",
        correo="admin@balances-b.com",
        cuentas=["Cuenta B"],
        conceptos={"Ingreso B": ("INCOME", ["Cuenta B"])},
        movimientos=[("Cuenta B", "Ingreso B", "INCOME", "999.00", utc(27), "Movimiento de la empresa B")],
    ),
    "VACIA": dict(
        nombre="Balances Empresa Sin Cuentas",
        correo="admin@balances-vacia.com",
        cuentas=[], conceptos={}, movimientos=[],
    ),
    "C": dict(
        nombre="Balances Empresa Pruebas",
        correo="admin@balances-c.com",
        cuentas=["Limites", "Centavos", "Fechas", "Anulable", "Cuenta B08"],
        conceptos={
            "Ingreso limites": ("INCOME", ["Limites"]),
            "Ingreso centavos": ("INCOME", ["Centavos"]),
            "Egreso centavos": ("EXPENSE", ["Centavos"]),
            "Ingreso fechas": ("INCOME", ["Fechas"]),
            "Ingreso anulable": ("INCOME", ["Anulable"]),
            "Ingreso B08": ("INCOME", ["Cuenta B08"]),
        },
        movimientos=[
            ("Limites", "Ingreso limites", "INCOME", "1.00", utc(25, 23, 59, 59), "B04 justo antes del inicio"),
            ("Limites", "Ingreso limites", "INCOME", "2.00", utc(26, 0, 0, 0), "B04 en el inicio"),
            ("Limites", "Ingreso limites", "INCOME", "4.00", utc(30, 23, 59, 59), "B04 al final del día 30"),
            ("Limites", "Ingreso limites", "INCOME", "8.00", utc(31, 0, 0, 0), "B04 medianoche del 31"),
            ("Centavos", "Ingreso centavos", "INCOME", "0.10", utc(27), "B06 ingreso 0.10"),
            ("Centavos", "Ingreso centavos", "INCOME", "0.20", utc(27), "B06 ingreso 0.20"),
            ("Centavos", "Egreso centavos", "EXPENSE", "0.30", utc(27), "B06 egreso 0.30"),
            ("Anulable", "Ingreso anulable", "INCOME", "100.00", utc(27), "B07 movimiento que se conserva"),
            ("Anulable", "Ingreso anulable", "INCOME", "50.00", utc(27), "B07 movimiento a anular"),
            ("Cuenta B08", "Ingreso B08", "INCOME", "300.00", utc(27), "B08 movimiento valido"),
        ],
    ),
    "ROJOS": dict(
        nombre="Balances Empresa Rojos",
        correo="admin@balances-rojos.com",
        cuentas=["Egreso"],
        conceptos={"Gasto de prueba": ("EXPENSE", ["Egreso"])},
        movimientos=[],  # el egreso de 50.00 se registra en GraphiQL (B15)
    ),
}


def crear_empresa(db, datos, password):
    company = company_service.create_company(db, name=datos["nombre"])
    admin = user_service.create_company_admin(
        db, company_id=company.id, name="Admin " + datos["nombre"],
        email=datos["correo"], password=password,
    )
    cuentas = {}
    for nombre in datos["cuentas"]:
        cuentas[nombre] = account_service.create_account(
            db, actor_company_user_id=admin.id, company_id=company.id,
            account_type="DEBIT", name=nombre,
        ).id
    conceptos = {}
    for nombre, (tipo, asignar) in datos["conceptos"].items():
        concepto = concept_service.create_concept(
            db, actor_company_user_id=admin.id, company_id=company.id,
            concept_type=tipo, name=nombre,
        )
        conceptos[nombre] = concepto.id
        for cuenta in asignar:
            account_service.assign_concept_to_account(
                db, actor_company_user_id=admin.id, account_id=cuentas[cuenta],
                concept_id=concepto.id,
            )
    for cuenta, concepto, tipo, monto, fecha, descripcion in datos["movimientos"]:
        transaction_service.create_transaction(
            db, actor_company_user_id=admin.id, account_id=cuentas[cuenta],
            concept_id=conceptos[concepto], transaction_type=tipo, amount=monto,
            transaction_date=fecha, short_description=descripcion,
        )
    if datos.get("consulta"):
        # createCompanyUser deja la membresía con el rol CONSULTA.
        user_service.create_company_user(
            db, actor_company_user_id=admin.id, company_id=company.id,
            name="Consulta " + datos["nombre"], email=datos["consulta"], password=password,
        )


def ids_de(db, nombre):
    company = db.scalars(select(Company).where(Company.name == nombre)).first()
    cuentas = {a.name: a.id for a in db.scalars(select(Account).where(Account.company_id == company.id))}
    conceptos = {c.name: c.id for c in db.scalars(select(Concept).where(Concept.company_id == company.id))}
    return company.id, cuentas, conceptos


def escribir(nombre, datos):
    with open(os.path.join(DESTINO, nombre), "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--password", required=True,
                        help="Contraseña de laboratorio para los usuarios de prueba")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        role_service.seed_access_catalog(db)
        for clave, datos in EMPRESAS.items():
            existe = db.scalars(select(Company).where(Company.name == datos["nombre"])).first()
            if existe:
                print(f"= {datos['nombre']}: ya existía, no se duplica.")
                continue
            crear_empresa(db, datos, args.password)
            print(f"+ {datos['nombre']}: creada.")

        ids = {clave: ids_de(db, datos["nombre"]) for clave, datos in EMPRESAS.items()}

    os.makedirs(DESTINO, exist_ok=True)
    periodo = {"from": "2026-10-26", "to": "2026-10-30"}
    _, a_cuentas, a_conceptos = ids["A"]
    _, b_cuentas, _ = ids["B"]
    _, c_cuentas, c_conceptos = ids["C"]
    _, r_cuentas, r_conceptos = ids["ROJOS"]

    escribir("periodo.json", periodo)
    for cuenta in ("Banco", "Caja", "Ahorro"):
        escribir(f"cuenta_{cuenta.lower()}.json", {"accountId": a_cuentas[cuenta], **periodo})
    escribir("b02_banco_dia_28.json", {"accountId": a_cuentas["Banco"], "from": "2026-10-28", "to": "2026-10-28"})
    escribir("b04_limites.json", {"accountId": c_cuentas["Limites"], **periodo})
    escribir("b05_fechas.json", {"accountId": c_cuentas["Fechas"], "from": "2026-10-27", "to": "2026-10-27"})
    escribir("b05_registrar.json", {
        "accountId": c_cuentas["Fechas"], "conceptId": c_conceptos["Ingreso fechas"],
        "type": "INCOME", "amount": "250.00", "date": "2026-10-27T12:00:00Z",
        "description": "B05 gasto del 27 capturado despues"})
    escribir("b06_centavos.json", {"accountId": c_cuentas["Centavos"], **periodo})
    escribir("b07_anulable.json", {"accountId": c_cuentas["Anulable"], **periodo})
    with SessionLocal() as db:
        anular = db.scalars(select(Transaction).where(
            Transaction.account_id == c_cuentas["Anulable"],
            Transaction.short_description == "B07 movimiento a anular")).first()
        consulta = db.scalars(select(Role).where(Role.code == "CONSULTA")).first()
        lectura = db.scalars(select(Permission).where(Permission.code == "transactions.read")).first()
    escribir("b07_anular.json", {"id": anular.id})
    escribir("b14_permiso.json", {"roleId": consulta.id, "permissionId": lectura.id})
    escribir("b08_cuenta.json", {"accountId": c_cuentas["Cuenta B08"], **periodo})
    escribir("b09_concepto.json", {"accountId": a_cuentas["Banco"], "conceptId": a_conceptos["Otros ingresos"]})
    escribir("b10_fechas_invertidas.json", {"from": "2026-10-30", "to": "2026-10-26"})
    escribir("b10_fecha_inexistente.json", {"from": "2026-02-30", "to": "2026-10-30"})
    escribir("b12_cuenta_ajena.json", {"accountId": b_cuentas["Cuenta B"], **periodo})
    escribir("b13_registrar.json", {
        "accountId": a_cuentas["Caja"], "conceptId": a_conceptos["Venta de contado"],
        "type": "INCOME", "amount": "10.00", "date": "2026-10-27T12:00:00Z",
        "description": "B13 intento de CONSULTA"})
    # Unidad III · Actividad 2: idempotencia de createTransaction (egreso de Banco).
    escribir("idempotencia_llave_1.json", {"input": {
        "accountId": a_cuentas["Banco"], "conceptId": a_conceptos["Pago de renta"],
        "transactionType": "EXPENSE", "amount": "100.00",
        "shortDescription": "Prueba de idempotencia", "idempotencyKey": "renta-noviembre-001"}})
    escribir("idempotencia_llave_2.json", {"input": {
        "accountId": a_cuentas["Banco"], "conceptId": a_conceptos["Pago de renta"],
        "transactionType": "EXPENSE", "amount": "100.00",
        "shortDescription": "Prueba de idempotencia", "idempotencyKey": "renta-noviembre-002"}})
    escribir("b15_egreso.json", {"accountId": r_cuentas["Egreso"], **periodo})
    escribir("b15_registrar.json", {
        "accountId": r_cuentas["Egreso"], "conceptId": r_conceptos["Gasto de prueba"],
        "type": "EXPENSE", "amount": "50.00", "date": "2026-10-27T12:00:00Z",
        "description": "B15 egreso en cuenta vacia"})

    print("\nVariables escritas en variables/balances/.\n")
    print("Usuarios de prueba (todos con la contraseña que indicaste):")
    for clave, datos in EMPRESAS.items():
        print(f"  {datos['nombre']:32} {datos['correo']}")
    print(f"  {'Balances Empresa A (CONSULTA)':32} {EMPRESAS['A']['consulta']}")


if __name__ == "__main__":
    main()
