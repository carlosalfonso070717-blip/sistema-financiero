"""Parte 1 · createTransaction idempotente.

Ejecutar desde la raíz del proyecto:
    python -m unittest tests.test_idempotencia -v
"""
import unittest
from unittest import mock

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.database import SessionLocal
from app.main import app
from app.models import IdempotencyKey, Transaction
from app.services import (
    account_service,
    company_service,
    concept_service,
    transaction_service,
    user_service,
)

PASSWORD = "Prueba-Idempotencia-1"

MUTACION = """mutation($input: CreateTransactionInput!) {
  createTransaction(input: $input) { id amount transactionType } }"""


class IdempotenciaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        with SessionLocal() as db:
            company = company_service.create_company(db, name="Empresa Idempotencia")
            admin = user_service.create_company_admin(
                db, company_id=company.id, name="Ana", email="ana@idempotencia.com",
                password=PASSWORD,
            )
            cuenta = account_service.create_account(
                db, actor_company_user_id=admin.id, company_id=company.id,
                account_type="CASH", name="Caja",
            )
            gasto = concept_service.create_concept(
                db, actor_company_user_id=admin.id, company_id=company.id,
                concept_type="EXPENSE", name="Renta",
            )
            account_service.assign_concept_to_account(
                db, actor_company_user_id=admin.id, account_id=cuenta.id, concept_id=gasto.id,
            )
            cls.admin, cls.cuenta, cls.gasto = admin.id, cuenta.id, gasto.id
        login = cls.client.post("/graphql", json={"query": (
            f'mutation {{ login(input: {{ email: "ana@idempotencia.com", password: "{PASSWORD}" }}) {{ token }} }}'
        )}).json()
        cls.headers = {"Authorization": f"Bearer {login['data']['login']['token']}"}

    def enviar(self, llave, monto="100.00"):
        variables = {"input": {
            "accountId": self.cuenta, "conceptId": self.gasto, "transactionType": "EXPENSE",
            "amount": monto, "idempotencyKey": llave,
        }}
        return self.client.post(
            "/graphql", json={"query": MUTACION, "variables": variables}, headers=self.headers
        ).json()

    def filas(self, llave=None):
        with SessionLocal() as db:
            if llave is None:
                return db.scalar(select(func.count()).select_from(Transaction)
                                 .where(Transaction.account_id == self.cuenta))
            return db.scalar(select(func.count()).select_from(IdempotencyKey)
                             .where(IdempotencyKey.key == llave))

    def test_misma_llave_devuelve_el_mismo_movimiento(self):
        antes = self.filas()
        primero = self.enviar("pago-renta-001")["data"]["createTransaction"]
        segundo = self.enviar("pago-renta-001")["data"]["createTransaction"]
        self.assertEqual(primero["id"], segundo["id"])
        self.assertEqual(self.filas(), antes + 1, "el reintento no inserta otro movimiento")
        self.assertEqual(self.filas("pago-renta-001"), 1)

    def test_otra_llave_crea_otro_movimiento_aunque_el_monto_sea_igual(self):
        antes = self.filas()
        a = self.enviar("renta-A")["data"]["createTransaction"]
        b = self.enviar("renta-B")["data"]["createTransaction"]
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(self.filas(), antes + 2)

    def test_misma_llave_con_otros_datos_se_rechaza(self):
        self.enviar("renta-C", "100.00")
        antes = self.filas()
        r = self.enviar("renta-C", "250.00")
        self.assertIsNone(r["data"])
        self.assertEqual(r["errors"][0]["extensions"]["code"], "IDEMPOTENCY_KEY_REUSED")
        self.assertEqual(self.filas(), antes)

    def test_sin_llave_cada_envio_es_un_movimiento(self):
        antes = self.filas()
        self.enviar(None)
        self.enviar(None)
        self.assertEqual(self.filas(), antes + 2)

    def test_dos_peticiones_simultaneas_quedan_en_una(self):
        """El índice único decide: la segunda choca al hacer commit y devuelve la primera."""
        primero = self.enviar("renta-carrera")["data"]["createTransaction"]
        antes = self.filas()
        with SessionLocal() as db:
            # Simula que la segunda petición buscó la llave antes de que la primera la guardara.
            original = transaction_service._buscar_llave
            llamadas = []

            def primera_vez_no_la_ve(db_, company_id, llave):
                llamadas.append(llave)
                return None if len(llamadas) == 1 else original(db_, company_id, llave)

            with mock.patch.object(transaction_service, "_buscar_llave", primera_vez_no_la_ve):
                segundo = transaction_service.create_transaction(
                    db, actor_company_user_id=self.admin, account_id=self.cuenta,
                    concept_id=self.gasto, transaction_type="EXPENSE", amount="100.00",
                    idempotency_key="renta-carrera",
                )
            self.assertEqual(segundo.id, primero["id"])
        self.assertEqual(self.filas(), antes, "el índice único impidió el duplicado")
        self.assertEqual(self.filas("renta-carrera"), 1)


if __name__ == "__main__":
    unittest.main()
