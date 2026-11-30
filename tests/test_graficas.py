"""Pruebas automáticas de las series para gráficas (Unidad III · Actividad 4).

G01, G04, G06 y G09 son obligatorias; además se comprueban G02, G03, G07, G08,
los días sin movimientos, el movimiento inactivo y el conjunto de visualización.

Los resultados esperados de los datos de control están escritos a mano (tabla 5.1
de la actividad); los del conjunto demo salen de scripts/preparar_demo.py, que los
calcula desde la lista de movimientos sin usar el servicio de balances.

    python -m unittest tests.test_graficas -v
"""
import sys
import os
import unittest
from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.services import account_service, company_service, concept_service
from app.services import transaction_service, user_service

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import preparar_demo  # noqa: E402

PASSWORD = "Prueba-Graficas-1"
CONTROL = {"from": "2026-10-26", "to": "2026-10-30"}


def utc(m, d, h=12):
    return datetime(2026, m, d, h, 0, 0, tzinfo=timezone.utc)


class Empresa:
    def __init__(self, nombre, correo):
        with SessionLocal() as db:
            company = company_service.create_company(db, name=nombre)
            admin = user_service.create_company_admin(
                db, company_id=company.id, name="Admin", email=correo, password=PASSWORD)
            self.id, self.admin, self.correo = company.id, admin.id, correo
        self.cuentas, self.conceptos = {}, {}

    def cuenta(self, nombre):
        with SessionLocal() as db:
            self.cuentas[nombre] = account_service.create_account(
                db, actor_company_user_id=self.admin, company_id=self.id,
                account_type="DEBIT", name=nombre).id

    def concepto(self, nombre, tipo, cuentas):
        with SessionLocal() as db:
            c = concept_service.create_concept(
                db, actor_company_user_id=self.admin, company_id=self.id,
                concept_type=tipo, name=nombre)
            for cuenta in cuentas:
                account_service.assign_concept_to_account(
                    db, actor_company_user_id=self.admin, account_id=self.cuentas[cuenta],
                    concept_id=c.id)
            self.conceptos[nombre] = c.id

    def movimiento(self, cuenta, concepto, tipo, monto, fecha):
        with SessionLocal() as db:
            return transaction_service.create_transaction(
                db, actor_company_user_id=self.admin, account_id=self.cuentas[cuenta],
                concept_id=self.conceptos[concepto], transaction_type=tipo,
                amount=monto, transaction_date=fecha).id

    def usuario_consulta(self, correo):
        with SessionLocal() as db:
            user_service.create_company_user(
                db, actor_company_user_id=self.admin, company_id=self.id,
                name="Consulta", email=correo, password=PASSWORD)


SERIE_CUENTA = """query($id: ID!, $from: Date!, $to: Date!) {
  accountFinancialSeries(accountId: $id, fromDate: $from, toDate: $to) {
    accountId accountName currency fromDate toDate openingBalance closingBalance
    points { date totalIncome totalExpense net balance } } }"""

SERIE_EMPRESA = """query($from: Date!, $to: Date!) {
  companyFinancialSeries(fromDate: $from, toDate: $to) {
    companyId currency fromDate toDate openingBalance closingBalance
    points { date totalIncome totalExpense net balance } } }"""

BALANCE_CUENTA = """query($id: ID!, $from: Date!, $to: Date!) {
  accountBalance(accountId: $id, fromDate: $from, toDate: $to) { closingBalance } }"""

GENERAL = """query($from: Date!, $to: Date!) {
  generalBalance(fromDate: $from, toDate: $to) {
    openingBalance closingBalance accounts { accountId accountName openingBalance closingBalance isInRed } } }"""


class GraficasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls._tokens = {}

        # Datos de control (tabla 5.1): los mismos importes de la actividad de balances.
        a = Empresa("Graficas Control A", "admin@graficas-a.com")
        for nombre in ("Banco", "Caja", "Ahorro"):
            a.cuenta(nombre)
        a.concepto("Ingreso de apertura", "INCOME", ["Banco"])
        a.concepto("Cobro de servicios", "INCOME", ["Banco"])
        a.concepto("Pago de renta", "EXPENSE", ["Banco"])
        a.concepto("Compra de materiales", "EXPENSE", ["Banco"])
        a.concepto("Venta de contado", "INCOME", ["Caja"])
        a.concepto("Pago de insumos", "EXPENSE", ["Caja"])
        a.movimiento("Banco", "Ingreso de apertura", "INCOME", "1000.00", utc(10, 25))
        a.movimiento("Banco", "Cobro de servicios", "INCOME", "3000.00", utc(10, 26))
        a.movimiento("Banco", "Pago de renta", "EXPENSE", "1200.00", utc(10, 27))
        a.movimiento("Banco", "Compra de materiales", "EXPENSE", "1000.00", utc(10, 28))
        a.movimiento("Caja", "Venta de contado", "INCOME", "500.00", utc(10, 26))
        a.movimiento("Caja", "Pago de insumos", "EXPENSE", "700.00", utc(10, 29))
        # Movimiento anulado: no debe aparecer en ninguna serie.
        anulado = a.movimiento("Banco", "Cobro de servicios", "INCOME", "777.00", utc(10, 27))
        with SessionLocal() as db:
            transaction_service.delete_transaction(
                db, actor_company_user_id=a.admin, transaction_id=anulado)
        a.usuario_consulta("consulta@graficas-a.com")
        cls.a = a

        # Otra empresa, para G09.
        b = Empresa("Graficas Control B", "admin@graficas-b.com")
        b.cuenta("Cuenta Secreta B")
        b.concepto("Ingreso B", "INCOME", ["Cuenta Secreta B"])
        b.movimiento("Cuenta Secreta B", "Ingreso B", "INCOME", "4321.00", utc(10, 27))
        cls.b = b

    # --- utilidades -------------------------------------------------------

    def token(self, correo):
        if correo not in self._tokens:
            r = self.client.post("/graphql", json={"query": (
                f'mutation {{ login(input: {{ email: "{correo}", password: "{PASSWORD}" }}) {{ token }} }}'
            )}).json()
            self._tokens[correo] = r["data"]["login"]["token"]
        return self._tokens[correo]

    def gql(self, query, variables, correo=None, token=None):
        headers = {}
        if correo or token:
            headers["Authorization"] = f"Bearer {token or self.token(correo)}"
        return self.client.post("/graphql", json={"query": query, "variables": variables},
                                headers=headers).json()

    def ok(self, respuesta, campo):
        self.assertNotIn("errors", respuesta, respuesta)
        return respuesta["data"][campo]

    def serie_cuenta(self, empresa, cuenta, periodo=CONTROL, correo=None):
        return self.ok(self.gql(SERIE_CUENTA, {"id": empresa.cuentas[cuenta], **periodo},
                                correo or empresa.correo), "accountFinancialSeries")

    def columnas(self, serie):
        return [(p["date"], p["totalIncome"], p["totalExpense"], p["net"], p["balance"])
                for p in serie["points"]]

    # --- G01 --------------------------------------------------------------

    def test_g01_banco_termina_en_1800(self):
        s = self.serie_cuenta(self.a, "Banco")
        self.assertEqual((s["accountName"], s["currency"], s["openingBalance"], s["closingBalance"]),
                         ("Banco", "MXN", "1000.00", "1800.00"))
        self.assertEqual(self.columnas(s), [
            ("2026-10-26", "3000.00", "0.00", "3000.00", "4000.00"),
            ("2026-10-27", "0.00", "1200.00", "-1200.00", "2800.00"),
            ("2026-10-28", "0.00", "1000.00", "-1000.00", "1800.00"),
            ("2026-10-29", "0.00", "0.00", "0.00", "1800.00"),
            ("2026-10-30", "0.00", "0.00", "0.00", "1800.00"),
        ])
        # El último punto coincide con accountBalance.closingBalance.
        balance = self.ok(self.gql(BALANCE_CUENTA, {"id": self.a.cuentas["Banco"], **CONTROL},
                                   self.a.correo), "accountBalance")
        self.assertEqual(s["points"][-1]["balance"], balance["closingBalance"])

    def test_g02_caja_termina_en_rojo(self):
        s = self.serie_cuenta(self.a, "Caja")
        self.assertEqual(s["closingBalance"], "-200.00")
        self.assertEqual([p["balance"] for p in s["points"]],
                         ["500.00", "500.00", "500.00", "-200.00", "-200.00"])

    def test_g03_ahorro_sin_movimientos(self):
        s = self.serie_cuenta(self.a, "Ahorro")
        self.assertEqual(len(s["points"]), 5, "cada día aparece aunque valga cero")
        self.assertTrue(all(p["totalIncome"] == p["totalExpense"] == p["balance"] == "0.00"
                            for p in s["points"]))
        self.assertEqual(s["closingBalance"], "0.00")

    # --- G04 --------------------------------------------------------------

    def test_g04_empresa_completa_termina_en_1600(self):
        s = self.ok(self.gql(SERIE_EMPRESA, CONTROL, self.a.correo), "companyFinancialSeries")
        self.assertEqual((s["companyId"], s["openingBalance"], s["closingBalance"]),
                         (self.a.id, "1000.00", "1600.00"))
        # Tabla 5.1 de la actividad, escrita a mano.
        self.assertEqual(self.columnas(s), [
            ("2026-10-26", "3500.00", "0.00", "3500.00", "4500.00"),
            ("2026-10-27", "0.00", "1200.00", "-1200.00", "3300.00"),
            ("2026-10-28", "0.00", "1000.00", "-1000.00", "2300.00"),
            ("2026-10-29", "0.00", "700.00", "-700.00", "1600.00"),
            ("2026-10-30", "0.00", "0.00", "0.00", "1600.00"),
        ])
        general = self.ok(self.gql(GENERAL, CONTROL, self.a.correo), "generalBalance")
        self.assertEqual(s["points"][-1]["balance"], general["closingBalance"])
        self.assertEqual(s["openingBalance"], general["openingBalance"])

    # --- G06 --------------------------------------------------------------

    def test_g06_suma_de_cierres_igual_al_cierre_general(self):
        general = self.ok(self.gql(GENERAL, CONTROL, self.a.correo), "generalBalance")
        cierres = [Decimal(c["closingBalance"]) for c in general["accounts"]]
        self.assertEqual(sum(cierres, Decimal("0.00")), Decimal(general["closingBalance"]))
        # Y cada serie por cuenta termina en el cierre de su cuenta.
        for c in general["accounts"]:
            s = self.ok(self.gql(SERIE_CUENTA, {"id": c["accountId"], **CONTROL}, self.a.correo),
                        "accountFinancialSeries")
            self.assertEqual(s["points"][-1]["balance"], c["closingBalance"], c["accountName"])
        self.assertEqual([c["isInRed"] for c in general["accounts"] if c["accountName"] == "Caja"], [True])

    # --- G07 y G08 ----------------------------------------------------------

    def test_g07_consulta_ve_graficas_y_no_escribe(self):
        s = self.serie_cuenta(self.a, "Banco", correo="consulta@graficas-a.com")
        self.assertEqual(s["closingBalance"], "1800.00")
        r = self.gql("""mutation($i: CreateTransactionInput!) { createTransaction(input: $i) { id } }""",
                     {"i": {"accountId": self.a.cuentas["Caja"], "conceptId": self.a.conceptos["Venta de contado"],
                            "transactionType": "INCOME", "amount": "1.00"}},
                     "consulta@graficas-a.com")
        self.assertEqual(r["errors"][0]["extensions"]["code"], "PERMISSION_DENIED")

    def test_g08_sin_token_o_token_invalido(self):
        for token in (None, "token-que-no-sirve"):
            for consulta, variables in ((SERIE_EMPRESA, CONTROL),
                                        (SERIE_CUENTA, {"id": self.a.cuentas["Banco"], **CONTROL})):
                r = self.gql(consulta, variables, token=token)
                self.assertIsNone(r.get("data"))
                self.assertEqual(r["errors"][0]["extensions"]["code"], "UNAUTHENTICATED")

    # --- G09 --------------------------------------------------------------

    def test_g09_cuenta_de_otra_empresa(self):
        ajena = self.b.cuentas["Cuenta Secreta B"]
        r = self.gql(SERIE_CUENTA, {"id": ajena, **CONTROL}, self.a.correo)
        self.assertIsNone(r.get("data"))
        error = r["errors"][0]
        self.assertEqual(error["extensions"]["code"], "ACCOUNT_NOT_FOUND")
        texto = str(r)
        self.assertNotIn("Cuenta Secreta B", texto)
        self.assertNotIn("4321", texto)
        # Una cuenta inexistente da exactamente el mismo mensaje.
        r2 = self.gql(SERIE_CUENTA, {"id": "00000000-0000-0000-0000-000000000000", **CONTROL},
                      self.a.correo)
        self.assertEqual(r2["errors"][0]["message"], error["message"])
        # La serie de la empresa A no incluye los movimientos de B.
        s = self.ok(self.gql(SERIE_EMPRESA, CONTROL, self.a.correo), "companyFinancialSeries")
        self.assertNotIn("4321.00", [p["totalIncome"] for p in s["points"]])

    # --- Reglas de la serie -------------------------------------------------

    def test_periodo_invalido_o_demasiado_largo(self):
        for periodo in ({"from": "2026-10-30", "to": "2026-10-26"},
                        {"from": "2024-01-01", "to": "2026-10-30"}):
            r = self.gql(SERIE_EMPRESA, periodo, self.a.correo)
            self.assertEqual(r["errors"][0]["extensions"]["code"], "VALIDATION_ERROR", periodo)

    def test_g05_cambiar_el_periodo_cambia_la_serie(self):
        un_dia = self.serie_cuenta(self.a, "Banco", {"from": "2026-10-28", "to": "2026-10-28"})
        self.assertEqual(self.columnas(un_dia),
                         [("2026-10-28", "0.00", "1000.00", "-1000.00", "1800.00")])
        self.assertEqual(un_dia["openingBalance"], "2800.00")


class ConjuntoDemoTest(unittest.TestCase):
    """El conjunto de visualización: lo que devuelve el API coincide con lo calculado por el script."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.movs = preparar_demo.generar_movimientos()
        preparar_demo.comprobar(cls.movs)
        with SessionLocal() as db:
            preparar_demo.cargar(db, PASSWORD, cls.movs)
        r = cls.client.post("/graphql", json={"query": (
            f'mutation {{ login(input: {{ email: "{preparar_demo.ADMIN}", password: "{PASSWORD}" }}) {{ token }} }}'
        )}).json()
        cls.headers = {"Authorization": f"Bearer {r['data']['login']['token']}"}

    def gql(self, query, variables):
        r = self.client.post("/graphql", json={"query": query, "variables": variables},
                             headers=self.headers).json()
        self.assertNotIn("errors", r, r)
        return r["data"]

    def test_serie_global_y_cuentas_coinciden_con_lo_esperado(self):
        cuentas, general, serie = preparar_demo.esperado(self.movs)
        periodo = {"from": "2026-11-01", "to": "2026-11-30"}
        s = self.gql(SERIE_EMPRESA, periodo)["companyFinancialSeries"]
        self.assertEqual(len(s["points"]), 30)
        self.assertEqual(
            [(p["date"], Decimal(p["totalIncome"]), Decimal(p["totalExpense"]), Decimal(p["balance"]))
             for p in s["points"]],
            [(d.isoformat(), ing, egr, saldo) for d, ing, egr, _, saldo in serie])
        self.assertEqual(Decimal(s["closingBalance"]), general["final"])

        g = self.gql(GENERAL, periodo)["generalBalance"]
        for c in g["accounts"]:
            esperada = cuentas[c["accountName"]]
            self.assertEqual(Decimal(c["openingBalance"]), esperada["inicial"], c["accountName"])
            self.assertEqual(Decimal(c["closingBalance"]), esperada["final"], c["accountName"])
        self.assertEqual([c["accountName"] for c in g["accounts"] if c["isInRed"]], ["Tarjeta Corporativa"])


if __name__ == "__main__":
    unittest.main()
