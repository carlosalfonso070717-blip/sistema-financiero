"""Pruebas automáticas de balances: B01, B04, B06 y B12.

Los resultados esperados están escritos a mano a partir de los datos de entrada
(la tabla de referencia de la actividad); no se calculan con el servicio de balances.

Ejecutar desde la raíz del proyecto:
    python -m unittest tests.test_balances -v
"""
import unittest
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.services import account_service, concept_service, company_service
from app.services import transaction_service, user_service
from app.database import SessionLocal

PASSWORD = "Prueba-Balances-1"


def utc(y, m, d, h=12, mi=0, s=0):
    return datetime(y, m, d, h, mi, s, tzinfo=timezone.utc)


class Empresa:
    """Crea una empresa con su administrador, cuentas y movimientos de prueba."""

    def __init__(self, nombre: str, correo: str):
        with SessionLocal() as db:
            company = company_service.create_company(db, name=nombre)
            admin = user_service.create_company_admin(
                db, company_id=company.id, name="Admin", email=correo, password=PASSWORD
            )
            self.id, self.admin, self.correo = company.id, admin.id, correo
        self.cuentas, self.conceptos = {}, {}

    def cuenta(self, nombre: str) -> str:
        with SessionLocal() as db:
            acc = account_service.create_account(
                db, actor_company_user_id=self.admin, company_id=self.id,
                account_type="DEBIT", name=nombre,
            )
            self.cuentas[nombre] = acc.id
        return acc.id

    def concepto(self, nombre: str, tipo: str, cuentas: list[str]) -> str:
        with SessionLocal() as db:
            c = concept_service.create_concept(
                db, actor_company_user_id=self.admin, company_id=self.id,
                concept_type=tipo, name=nombre,
            )
            for cuenta in cuentas:
                account_service.assign_concept_to_account(
                    db, actor_company_user_id=self.admin,
                    account_id=self.cuentas[cuenta], concept_id=c.id,
                )
            self.conceptos[nombre] = c.id
        return c.id

    def movimiento(self, cuenta: str, concepto: str, tipo: str, monto: str, fecha: datetime):
        with SessionLocal() as db:
            transaction_service.create_transaction(
                db, actor_company_user_id=self.admin, account_id=self.cuentas[cuenta],
                concept_id=self.conceptos[concepto], transaction_type=tipo,
                amount=monto, transaction_date=fecha,
            )


class BalancesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

        # Empresa A: el conjunto de referencia de la actividad.
        a = Empresa("Balances Empresa A", "admin@balances-a.com")
        for nombre in ("Banco", "Caja", "Ahorro"):
            a.cuenta(nombre)
        a.concepto("Ingreso de apertura", "INCOME", ["Banco"])
        a.concepto("Cobro de servicios", "INCOME", ["Banco"])
        a.concepto("Pago de renta", "EXPENSE", ["Banco"])
        a.concepto("Compra de materiales", "EXPENSE", ["Banco"])
        a.concepto("Venta de contado", "INCOME", ["Caja"])
        a.concepto("Pago de insumos", "EXPENSE", ["Caja"])
        a.movimiento("Banco", "Ingreso de apertura", "INCOME", "1000.00", utc(2026, 10, 25))
        a.movimiento("Banco", "Cobro de servicios", "INCOME", "3000.00", utc(2026, 10, 26))
        a.movimiento("Banco", "Pago de renta", "EXPENSE", "1200.00", utc(2026, 10, 27))
        a.movimiento("Banco", "Compra de materiales", "EXPENSE", "1000.00", utc(2026, 10, 28))
        a.movimiento("Caja", "Venta de contado", "INCOME", "500.00", utc(2026, 10, 26))
        a.movimiento("Caja", "Pago de insumos", "EXPENSE", "700.00", utc(2026, 10, 29))
        cls.a = a

        # Empresa B: otra empresa, para B12.
        b = Empresa("Balances Empresa B", "admin@balances-b.com")
        b.cuenta("Cuenta B")
        b.concepto("Ingreso B", "INCOME", ["Cuenta B"])
        b.movimiento("Cuenta B", "Ingreso B", "INCOME", "999.00", utc(2026, 10, 27))
        cls.b = b

        # Empresa C: límites de fecha (B04) y centavos (B06).
        c = Empresa("Balances Empresa C", "admin@balances-c.com")
        c.cuenta("Limites")
        c.cuenta("Centavos")
        c.concepto("Ingreso limites", "INCOME", ["Limites"])
        c.concepto("Ingreso centavos", "INCOME", ["Centavos"])
        c.concepto("Egreso centavos", "EXPENSE", ["Centavos"])
        c.movimiento("Limites", "Ingreso limites", "INCOME", "1.00", utc(2026, 10, 25, 23, 59, 59))
        c.movimiento("Limites", "Ingreso limites", "INCOME", "2.00", utc(2026, 10, 26, 0, 0, 0))
        c.movimiento("Limites", "Ingreso limites", "INCOME", "4.00", utc(2026, 10, 30, 23, 59, 59))
        c.movimiento("Limites", "Ingreso limites", "INCOME", "8.00", utc(2026, 10, 31, 0, 0, 0))
        c.movimiento("Centavos", "Ingreso centavos", "INCOME", "0.10", utc(2026, 10, 27))
        c.movimiento("Centavos", "Ingreso centavos", "INCOME", "0.20", utc(2026, 10, 27))
        c.movimiento("Centavos", "Egreso centavos", "EXPENSE", "0.30", utc(2026, 10, 27))
        cls.c = c

    # --- utilidades -------------------------------------------------------

    def token(self, correo: str) -> str:
        r = self.client.post("/graphql", json={"query": (
            f'mutation {{ login(input: {{ email: "{correo}", password: "{PASSWORD}" }}) {{ token }} }}'
        )}).json()
        return r["data"]["login"]["token"]

    def gql(self, query: str, variables: dict, correo: str) -> dict:
        headers = {"Authorization": f"Bearer {self.token(correo)}"}
        return self.client.post(
            "/graphql", json={"query": query, "variables": variables}, headers=headers
        ).json()

    CUENTA = """query($id: ID!, $from: Date!, $to: Date!) {
      accountBalance(accountId: $id, fromDate: $from, toDate: $to) {
        accountId accountName isActive openingBalance totalIncome totalExpense
        profit closingBalance isInRed } }"""

    GENERAL = """query($from: Date!, $to: Date!) {
      generalBalance(fromDate: $from, toDate: $to) {
        companyId currency fromDate toDate openingBalance totalIncome totalExpense
        profit closingBalance isInRed accountsInRed
        accounts { accountId accountName closingBalance isInRed } } }"""

    def cuenta(self, empresa, nombre, desde="2026-10-26", hasta="2026-10-30"):
        r = self.gql(self.CUENTA, {"id": empresa.cuentas[nombre], "from": desde, "to": hasta},
                     empresa.correo)
        self.assertNotIn("errors", r, r)
        return r["data"]["accountBalance"]

    def assertBalance(self, real, esperado):
        for campo, valor in esperado.items():
            self.assertEqual(real[campo], valor, f"{campo}: {real}")

    # --- B01 --------------------------------------------------------------

    def test_b01_tabla_de_referencia(self):
        self.assertBalance(self.cuenta(self.a, "Banco"), {
            "openingBalance": "1000.00", "totalIncome": "3000.00", "totalExpense": "2200.00",
            "profit": "800.00", "closingBalance": "1800.00", "isInRed": False})
        self.assertBalance(self.cuenta(self.a, "Caja"), {
            "openingBalance": "0.00", "totalIncome": "500.00", "totalExpense": "700.00",
            "profit": "-200.00", "closingBalance": "-200.00", "isInRed": True})
        self.assertBalance(self.cuenta(self.a, "Ahorro"), {
            "openingBalance": "0.00", "totalIncome": "0.00", "totalExpense": "0.00",
            "profit": "0.00", "closingBalance": "0.00", "isInRed": False})

        r = self.gql(self.GENERAL, {"from": "2026-10-26", "to": "2026-10-30"}, self.a.correo)
        self.assertNotIn("errors", r, r)
        g = r["data"]["generalBalance"]
        self.assertBalance(g, {
            "companyId": self.a.id, "currency": "MXN", "fromDate": "2026-10-26",
            "toDate": "2026-10-30", "openingBalance": "1000.00", "totalIncome": "3500.00",
            "totalExpense": "2900.00", "profit": "600.00", "closingBalance": "1600.00",
            "isInRed": False, "accountsInRed": 1})
        self.assertEqual({x["accountName"] for x in g["accounts"]}, {"Banco", "Caja", "Ahorro"})
        ids = [x["accountId"] for x in g["accounts"]]
        self.assertEqual(ids, sorted(ids), "el detalle va ordenado por accountId")

    def test_b02_banco_solo_el_28(self):
        self.assertBalance(self.cuenta(self.a, "Banco", "2026-10-28", "2026-10-28"), {
            "openingBalance": "2800.00", "totalIncome": "0.00", "totalExpense": "1000.00",
            "profit": "-1000.00", "closingBalance": "1800.00", "isInRed": False})

    # --- B04 --------------------------------------------------------------

    def test_b04_limites_del_periodo(self):
        # 25 23:59:59 -> saldo inicial; 26 00:00:00 y 30 23:59:59 -> período; 31 00:00:00 -> fuera.
        self.assertBalance(self.cuenta(self.c, "Limites"), {
            "openingBalance": "1.00", "totalIncome": "6.00", "totalExpense": "0.00",
            "profit": "6.00", "closingBalance": "7.00", "isInRed": False})

    # --- B06 --------------------------------------------------------------

    def test_b06_centavos_exactos(self):
        self.assertBalance(self.cuenta(self.c, "Centavos"), {
            "openingBalance": "0.00", "totalIncome": "0.30", "totalExpense": "0.30",
            "profit": "0.00", "closingBalance": "0.00", "isInRed": False})

    # --- B12 --------------------------------------------------------------

    def test_b12_cuenta_de_otra_empresa(self):
        r = self.gql(self.CUENTA, {"id": self.b.cuentas["Cuenta B"], "from": "2026-10-26",
                                   "to": "2026-10-30"}, self.a.correo)
        self.assertIsNone(r["data"])
        self.assertEqual(r["errors"][0]["message"], "Cuenta no disponible.")
        self.assertNotIn("999", str(r))
        self.assertNotIn("Cuenta B", str(r))

        # Una cuenta inexistente responde exactamente igual.
        r2 = self.gql(self.CUENTA, {"id": "00000000-0000-4000-8000-000000000000",
                                    "from": "2026-10-26", "to": "2026-10-30"}, self.a.correo)
        self.assertEqual(r2["errors"][0]["message"], r["errors"][0]["message"])

        g = self.gql(self.GENERAL, {"from": "2026-10-26", "to": "2026-10-30"}, self.a.correo)
        nombres = {x["accountName"] for x in g["data"]["generalBalance"]["accounts"]}
        self.assertEqual(nombres, {"Banco", "Caja", "Ahorro"})


if __name__ == "__main__":
    unittest.main()
