"""Datos de visualización de la Unidad III · Actividad 4 (gráficas financieras).

Uso, desde la raíz del proyecto:
    python scripts/preparar_demo.py --password UNA_CLAVE_DE_LABORATORIO
    python scripts/preparar_demo.py --password UNA_CLAVE_DE_LABORATORIO --reiniciar
    python scripts/preparar_demo.py --resumen

Crea una empresa ficticia ("Comercializadora Demo Gráficas") con 4 cuentas,
6 conceptos y movimientos del 1 al 30 de noviembre de 2026, más 5 movimientos
anteriores al período y 1 movimiento inactivo. Los importes salen de un
generador con semilla fija: cada ejecución produce exactamente los mismos datos.

--reiniciar  borra la empresa demo (y solo esa) y la vuelve a crear.
--resumen    no toca la base: imprime los resultados esperados, calculados aquí
             a partir de la lista de movimientos, sin usar el servicio de balances.

También escribe en variables/graficas/ los JSON con los id reales para GraphiQL.
La contraseña no se guarda en ningún archivo.
"""
import argparse
import json
import os
import random
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import delete, select  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import (  # noqa: E402
    Account, AccountConcept, Company, CompanyUser, CompanyUserRole, Concept,
    IdempotencyKey, Transaction, User,
)
from app.services import (  # noqa: E402
    account_service, company_service, concept_service, role_service,
    transaction_service, user_service,
)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESTINO = os.path.join(RAIZ, "variables", "graficas")

SEMILLA = 20261130
EMPRESA = "Comercializadora Demo Gráficas"
ADMIN = "admin@demo-graficas.com"
CONSULTA = "consulta@demo-graficas.com"
DESDE, HASTA = date(2026, 11, 1), date(2026, 11, 30)
DIAS_SIN_MOVIMIENTOS = {8, 15, 22, 29}
INVERSION_SIN_MOVIMIENTOS = range(10, 25)  # del 10 al 24 de noviembre

# cuenta -> tipo de cuenta
CUENTAS = {
    "Banco Operativo": "DEBIT",
    "Caja Chica": "CASH",
    "Tarjeta Corporativa": "CREDIT",
    "Inversión": "INVESTMENT",
}

# concepto -> (tipo, rango de importes en pesos, cuentas a las que se asigna)
CONCEPTOS = {
    "Ventas de mostrador": ("INCOME", (300, 4_000), ["Banco Operativo", "Caja Chica"]),
    "Servicios de consultoría": ("INCOME", (2_000, 15_000), ["Banco Operativo"]),
    "Intereses ganados": ("INCOME", (50, 600), ["Banco Operativo", "Inversión"]),
    "Nómina": ("EXPENSE", (16_500, 16_500), ["Banco Operativo"]),
    "Proveedores": ("EXPENSE", (500, 9_000), ["Banco Operativo", "Caja Chica", "Tarjeta Corporativa"]),
    "Servicios y renta": ("EXPENSE", (200, 6_500), ["Banco Operativo", "Caja Chica", "Tarjeta Corporativa", "Inversión"]),
}

# Conceptos que usa cada cuenta en los movimientos aleatorios.
USO = {
    "Banco Operativo": ["Ventas de mostrador", "Servicios de consultoría", "Servicios de consultoría",
                        "Proveedores", "Servicios y renta", "Intereses ganados"],
    "Caja Chica": ["Ventas de mostrador", "Ventas de mostrador", "Ventas de mostrador",
                   "Proveedores", "Servicios y renta"],
    "Tarjeta Corporativa": ["Proveedores", "Servicios y renta"],
    "Inversión": ["Intereses ganados", "Servicios y renta"],
}
PESOS_CUENTA = {"Banco Operativo": 45, "Caja Chica": 25, "Tarjeta Corporativa": 20, "Inversión": 10}
# Los gastos de caja, tarjeta e inversión (comisiones) son más chicos que los del banco (% del rango).
ESCALA_GASTOS = {"Caja Chica": 30, "Tarjeta Corporativa": 40, "Inversión": 5}


def utc(d: date, hora: int) -> datetime:
    return datetime(d.year, d.month, d.day, hora, 0, 0, tzinfo=timezone.utc)


def importe(rng: random.Random, concepto: str, escala: int = 100) -> Decimal:
    """Importe con centavos dentro del rango del concepto; escala en % para cuentas chicas."""
    minimo, maximo = CONCEPTOS[concepto][1]
    centavos = rng.randint(minimo * escala, maximo * escala)
    return (Decimal(centavos) / 100).quantize(Decimal("0.01"))


def generar_movimientos():
    """Lista determinista de movimientos: (cuenta, concepto, tipo, importe, fecha, activo, descripción)."""
    rng = random.Random(SEMILLA)
    movs = []

    # 5 movimientos anteriores al período (última semana de octubre): forman el saldo inicial.
    anteriores = [
        ("Banco Operativo", "Servicios de consultoría", Decimal("48000.00"), date(2026, 10, 26)),
        ("Banco Operativo", "Ventas de mostrador", Decimal("3200.50"), date(2026, 10, 28)),
        ("Caja Chica", "Ventas de mostrador", Decimal("1800.00"), date(2026, 10, 29)),
        ("Inversión", "Intereses ganados", Decimal("540.25"), date(2026, 10, 30)),
        ("Tarjeta Corporativa", "Proveedores", Decimal("1500.00"), date(2026, 10, 31)),
    ]
    for cuenta, concepto, monto, dia in anteriores:
        movs.append((cuenta, concepto, CONCEPTOS[concepto][0], monto, utc(dia, 10), True,
                     "Saldo anterior al período"))

    # Nómina fija quincenal en el banco.
    for dia in (date(2026, 11, 13), date(2026, 11, 30)):
        movs.append(("Banco Operativo", "Nómina", "EXPENSE", Decimal("16500.00"), utc(dia, 9), True,
                     "Nómina quincenal"))

    # Rendimientos de la inversión fuera de su subperíodo sin movimientos.
    for dia, monto in ((date(2026, 11, 3), Decimal("412.80")), (date(2026, 11, 27), Decimal("398.15"))):
        movs.append(("Inversión", "Intereses ganados", "INCOME", monto, utc(dia, 8), True,
                     "Rendimiento de la inversión"))

    cuentas = list(PESOS_CUENTA)
    pesos = list(PESOS_CUENTA.values())
    dia = DESDE
    while dia <= HASTA:
        if dia.day not in DIAS_SIN_MOVIMIENTOS:
            for n in range(rng.choice([1, 2, 2, 3])):
                cuenta = rng.choices(cuentas, weights=pesos)[0]
                if cuenta == "Inversión" and dia.day in INVERSION_SIN_MOVIMIENTOS:
                    cuenta = "Banco Operativo"
                concepto = rng.choice(USO[cuenta])
                tipo = CONCEPTOS[concepto][0]
                escala = ESCALA_GASTOS.get(cuenta, 100) if tipo == "EXPENSE" else 100
                movs.append((cuenta, concepto, tipo, importe(rng, concepto, escala),
                             utc(dia, 11 + n), True, f"{concepto} del {dia.day} de noviembre"))
        dia += timedelta(days=1)

    # 1 movimiento que se registra y luego se anula: no debe aparecer en ningún total.
    movs.append(("Banco Operativo", "Proveedores", "EXPENSE", Decimal("9999.99"),
                 utc(date(2026, 11, 18), 16), False, "Movimiento anulado (no cuenta)"))
    return movs


def esperado(movs):
    """Resultados esperados, calculados aquí a mano a partir de la lista (sin el servicio)."""
    inicio = datetime.combine(DESDE, datetime.min.time(), tzinfo=timezone.utc)
    fin = datetime.combine(HASTA + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
    cuentas = {c: {"inicial": Decimal("0.00"), "ingresos": Decimal("0.00"), "egresos": Decimal("0.00")}
               for c in CUENTAS}
    por_dia = defaultdict(lambda: [Decimal("0.00"), Decimal("0.00")])
    for cuenta, _, tipo, monto, fecha, activo, _ in movs:
        if not activo or fecha >= fin:
            continue
        signo = monto if tipo == "INCOME" else -monto
        if fecha < inicio:
            cuentas[cuenta]["inicial"] += signo
        else:
            cuentas[cuenta]["ingresos" if tipo == "INCOME" else "egresos"] += monto
            por_dia[fecha.date()][0 if tipo == "INCOME" else 1] += monto
    for c in cuentas.values():
        c["final"] = c["inicial"] + c["ingresos"] - c["egresos"]
    general = {k: sum((c[k] for c in cuentas.values()), Decimal("0.00"))
               for k in ("inicial", "ingresos", "egresos", "final")}
    serie, saldo, dia = [], general["inicial"], DESDE
    while dia <= HASTA:
        ing, egr = por_dia.get(dia, (Decimal("0.00"), Decimal("0.00")))
        saldo += ing - egr
        serie.append((dia, ing, egr, ing - egr, saldo))
        dia += timedelta(days=1)
    return cuentas, general, serie


def comprobar(movs):
    """Las condiciones mínimas de la actividad (sección 5.2). Si alguna falla, no se cargan datos."""
    activos = [m for m in movs if m[5] and DESDE <= m[4].date() <= HASTA]
    anteriores = [m for m in movs if m[5] and m[4].date() < DESDE]
    dias = {m[4].date() for m in activos}
    cuentas, general, _ = esperado(movs)
    ingreso_y_egreso = any({m[2] for m in activos if m[4].date() == d} == {"INCOME", "EXPENSE"} for d in dias)
    reglas = {
        "40 movimientos activos en el período": len(activos) >= 40,
        "20 días distintos con movimientos": len(dias) >= 20,
        "3 días sin movimientos": (HASTA - DESDE).days + 1 - len(dias) >= 3,
        "5 movimientos anteriores": len(anteriores) >= 5,
        "1 movimiento inactivo": any(not m[5] for m in movs),
        "un día con ingresos y egresos": ingreso_y_egreso,
        "una cuenta en rojo": any(c["final"] < 0 for c in cuentas.values()),
        "saldo general final positivo": general["final"] > 0,
        "movimientos en todas las cuentas": {m[0] for m in activos} == set(CUENTAS),
        "más de un concepto por tipo": all(
            len({m[1] for m in activos if m[2] == t}) > 1 for t in ("INCOME", "EXPENSE")),
    }
    fallas = [r for r, ok in reglas.items() if not ok]
    if fallas:
        raise SystemExit("El conjunto no cumple: " + ", ".join(fallas))
    return len(activos), len(dias), len(anteriores)


def borrar_empresa(db, company_id):
    """Borra la empresa demo y todo lo que depende de ella (solo esa empresa)."""
    cuentas = select(Account.id).where(Account.company_id == company_id)
    membresias = select(CompanyUser.id).where(CompanyUser.company_id == company_id)
    usuarios = list(db.scalars(select(CompanyUser.user_id).where(CompanyUser.company_id == company_id)))
    db.execute(delete(IdempotencyKey).where(IdempotencyKey.company_id == company_id))
    db.execute(delete(Transaction).where(Transaction.account_id.in_(cuentas)))
    db.execute(delete(AccountConcept).where(AccountConcept.account_id.in_(cuentas)))
    db.execute(delete(Account).where(Account.company_id == company_id))
    db.execute(delete(Concept).where(Concept.company_id == company_id))
    db.execute(delete(CompanyUserRole).where(CompanyUserRole.company_user_id.in_(membresias)))
    db.execute(delete(CompanyUser).where(CompanyUser.company_id == company_id))
    for user_id in usuarios:
        # Un usuario solo se borra si no pertenece a otra empresa.
        if not db.scalars(select(CompanyUser).where(CompanyUser.user_id == user_id)).first():
            db.execute(delete(User).where(User.id == user_id))
    db.execute(delete(Company).where(Company.id == company_id))
    db.commit()


def cargar(db, password, movs):
    company = company_service.create_company(db, name=EMPRESA)
    admin = user_service.create_company_admin(
        db, company_id=company.id, name="Admin Demo Gráficas", email=ADMIN, password=password)
    cuentas = {}
    for nombre, tipo in CUENTAS.items():
        cuentas[nombre] = account_service.create_account(
            db, actor_company_user_id=admin.id, company_id=company.id,
            account_type=tipo, name=nombre).id
    conceptos = {}
    for nombre, (tipo, _, asignar) in CONCEPTOS.items():
        concepto = concept_service.create_concept(
            db, actor_company_user_id=admin.id, company_id=company.id,
            concept_type=tipo, name=nombre)
        conceptos[nombre] = concepto.id
        for cuenta in asignar:
            account_service.assign_concept_to_account(
                db, actor_company_user_id=admin.id, account_id=cuentas[cuenta], concept_id=concepto.id)
    for cuenta, concepto, tipo, monto, fecha, activo, descripcion in movs:
        t = transaction_service.create_transaction(
            db, actor_company_user_id=admin.id, account_id=cuentas[cuenta],
            concept_id=conceptos[concepto], transaction_type=tipo, amount=str(monto),
            transaction_date=fecha, short_description=descripcion)
        if not activo:
            transaction_service.delete_transaction(
                db, actor_company_user_id=admin.id, transaction_id=t.id)
    # createCompanyUser deja la membresía con el rol CONSULTA (G07).
    user_service.create_company_user(
        db, actor_company_user_id=admin.id, company_id=company.id,
        name="Consulta Demo Gráficas", email=CONSULTA, password=password)
    return company.id


def escribir(nombre, datos):
    os.makedirs(DESTINO, exist_ok=True)
    with open(os.path.join(DESTINO, nombre), "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)
        f.write("\n")


def escribir_variables(db):
    def cuentas_de(nombre_empresa):
        company = db.scalars(select(Company).where(Company.name == nombre_empresa)).first()
        if company is None:
            return None
        return {a.name: a.id for a in db.scalars(select(Account).where(Account.company_id == company.id))}

    control = {"from": "2026-10-26", "to": "2026-10-30"}
    demo = {"from": DESDE.isoformat(), "to": HASTA.isoformat()}
    escribir("periodo_control.json", control)
    escribir("periodo_demo.json", demo)

    a = cuentas_de("Balances Empresa A")
    b = cuentas_de("Balances Empresa B")
    if a:
        escribir("g01_banco.json", {"accountId": a["Banco"], **control})
        escribir("g02_caja.json", {"accountId": a["Caja"], **control})
        escribir("g03_ahorro.json", {"accountId": a["Ahorro"], **control})
    else:
        print("! No existe 'Balances Empresa A': corre antes scripts/preparar_balances.py (G01 a G04).")
    if b:
        escribir("g09_cuenta_ajena.json", {"accountId": b["Cuenta B"], **control})

    d = cuentas_de(EMPRESA)
    escribir("demo_banco.json", {"accountId": d["Banco Operativo"], **demo})
    escribir("demo_tarjeta.json", {"accountId": d["Tarjeta Corporativa"], **demo})
    escribir("demo_inversion.json", {"accountId": d["Inversión"], **demo})
    company = db.scalars(select(Company).where(Company.name == EMPRESA)).first()
    venta = db.scalars(select(Concept).where(Concept.company_id == company.id,
                                             Concept.name == "Ventas de mostrador")).first()
    escribir("g10_registrar.json", {"input": {
        "accountId": d["Caja Chica"], "conceptId": venta.id, "transactionType": "INCOME",
        "amount": "2500.00", "transactionDate": "2026-11-20T18:00:00Z",
        "shortDescription": "G10 venta registrada en la demostración"}})


def dinero(v: Decimal) -> str:
    signo = "-" if v < 0 else ""
    return f"{signo}{abs(v):,.2f}"


def resumen(movs):
    activos, dias, anteriores = comprobar(movs)
    cuentas, general, serie = esperado(movs)
    print(f"Semilla {SEMILLA} · período {DESDE} a {HASTA}")
    print(f"Movimientos activos en el período: {activos} · días con movimientos: {dias} · "
          f"anteriores: {anteriores} · inactivos: {sum(1 for m in movs if not m[5])}\n")
    print("| Cuenta | Saldo inicial | Ingresos | Egresos | Saldo final |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for nombre, c in cuentas.items():
        print(f"| {nombre} | {dinero(c['inicial'])} | {dinero(c['ingresos'])} | "
              f"{dinero(c['egresos'])} | {dinero(c['final'])} |")
    print(f"| **General** | {dinero(general['inicial'])} | {dinero(general['ingresos'])} | "
          f"{dinero(general['egresos'])} | {dinero(general['final'])} |\n")
    print("| Fecha | Ingresos | Egresos | Net | Saldo acumulado |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for dia, ing, egr, net, saldo in serie:
        print(f"| {dia.isoformat()} | {dinero(ing)} | {dinero(egr)} | {dinero(net)} | {dinero(saldo)} |")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--password", help="Contraseña de laboratorio para los usuarios demo")
    parser.add_argument("--reiniciar", action="store_true", help="Borra la empresa demo y la vuelve a crear")
    parser.add_argument("--resumen", action="store_true", help="Solo imprime los resultados esperados")
    args = parser.parse_args()

    movs = generar_movimientos()
    if args.resumen:
        resumen(movs)
        return
    if not args.password:
        parser.error("--password es obligatorio para cargar los datos")
    comprobar(movs)

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        role_service.seed_access_catalog(db)
        existe = db.scalars(select(Company).where(Company.name == EMPRESA)).first()
        if existe and args.reiniciar:
            borrar_empresa(db, existe.id)
            print(f"- {EMPRESA}: borrada.")
            existe = None
        if existe:
            print(f"= {EMPRESA}: ya existía, no se duplica (usa --reiniciar para restaurarla).")
        else:
            cargar(db, args.password, movs)
            print(f"+ {EMPRESA}: creada con {len(movs)} movimientos (1 inactivo).")
        escribir_variables(db)

    print("\nVariables escritas en variables/graficas/.")
    print(f"Usuarios: {ADMIN} (ADMINISTRADOR) y {CONSULTA} (CONSULTA), con la contraseña indicada.")
    print("Período de la demostración: del 2026-11-01 al 2026-11-30.")


if __name__ == "__main__":
    main()
