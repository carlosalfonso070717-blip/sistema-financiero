"""Parte 2 · Lecturas y altas del dashboard administrativo.

Ejecutar desde la raíz del proyecto:
    python -m unittest tests.test_admin -v
"""
import unittest

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.services import company_service, user_service

PASSWORD = "Prueba-Admin-1"


class AdminTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        with SessionLocal() as db:
            a = company_service.create_company(db, name="Empresa Admin A")
            admin = user_service.create_company_admin(
                db, company_id=a.id, name="Ana Admin", email="ana@admin-a.com", password=PASSWORD)
            # createCompanyUser deja la membresía con el rol CONSULTA.
            consulta = user_service.create_company_user(
                db, actor_company_user_id=admin.id, company_id=a.id, name="Pedro Consulta",
                email="pedro@admin-a.com", password=PASSWORD)
            b = company_service.create_company(db, name="Empresa Admin B")
            user_service.create_company_admin(
                db, company_id=b.id, name="Beto", email="beto@admin-b.com", password=PASSWORD)
            cls.a, cls.b, cls.admin, cls.consulta = a.id, b.id, admin.id, consulta.id

    def gql(self, query, variables=None, correo=None):
        headers = {}
        if correo:
            login = self.client.post("/graphql", json={"query": (
                f'mutation {{ login(input: {{ email: "{correo}", password: "{PASSWORD}" }}) {{ token }} }}'
            )}).json()
            headers["Authorization"] = f"Bearer {login['data']['login']['token']}"
        return self.client.post("/graphql", json={"query": query, "variables": variables or {}},
                                headers=headers).json()

    def codigo(self, r):
        return r["errors"][0]["extensions"]["code"]

    USUARIOS = "query($c: ID!) { companyUsers(companyId: $c) { id isAdmin isActive role { code } user { name email } } }"

    def test_permisos_de_la_sesion(self):
        admin = self.gql("{ myPermissions }", correo="ana@admin-a.com")["data"]["myPermissions"]
        consulta = self.gql("{ myPermissions }", correo="pedro@admin-a.com")["data"]["myPermissions"]
        self.assertIn("company.users.write", admin)
        self.assertIn("accounts.write", admin)
        self.assertIn("company.users.read", consulta)
        self.assertFalse([p for p in consulta if p.endswith(".write")])

    def test_usuarios_de_la_empresa_de_la_sesion(self):
        r = self.gql(self.USUARIOS, {"c": self.a}, "ana@admin-a.com")
        filas = r["data"]["companyUsers"]
        por_correo = {f["user"]["email"]: f for f in filas}
        self.assertTrue({"ana@admin-a.com", "pedro@admin-a.com"} <= set(por_correo))
        self.assertNotIn("beto@admin-b.com", por_correo, "solo la empresa de la sesión")
        self.assertEqual(sum(f["isAdmin"] for f in filas), 1)
        self.assertEqual(por_correo["ana@admin-a.com"]["role"]["code"], "ADMINISTRADOR")
        self.assertEqual(por_correo["pedro@admin-a.com"]["role"]["code"], "CONSULTA")

    def test_usuarios_requieren_token_y_misma_empresa(self):
        self.assertEqual(self.codigo(self.gql(self.USUARIOS, {"c": self.a})), "UNAUTHENTICATED")
        r = self.gql(self.USUARIOS, {"c": self.a}, "beto@admin-b.com")
        self.assertEqual(self.codigo(r), "COMPANY_MISMATCH")
        self.assertNotIn("ana@admin-a.com", str(r))

    def test_la_contrasena_no_es_un_campo_consultable(self):
        r = self.gql("query($c: ID!) { companyUsers(companyId: $c) { user { passwordHash } } }",
                     {"c": self.a}, "ana@admin-a.com")
        self.assertIn("errors", r)
        campos = self.gql('{ __type(name: "User") { fields { name } } }')["data"]["__type"]["fields"]
        self.assertFalse([c for c in campos if "password" in c["name"].lower()])

    def test_consulta_lee_pero_no_da_de_alta(self):
        self.assertNotIn("errors", self.gql(self.USUARIOS, {"c": self.a}, "pedro@admin-a.com"))
        r = self.gql("""mutation($c: ID!) { createCompanyUser(input: {
            companyId: $c, name: "Nuevo", email: "nuevo@admin-a.com", password: "Clave-Nueva-1" }) { id } }""",
                     {"c": self.a}, "pedro@admin-a.com")
        self.assertEqual(self.codigo(r), "PERMISSION_DENIED")

    def test_alta_correo_duplicado_y_baja_logica(self):
        alta = """mutation($c: ID!, $e: String!) { createCompanyUser(input: {
            companyId: $c, name: "Luis", email: $e, password: "Clave-Luis-1" }) { id isActive } }"""
        nuevo = self.gql(alta, {"c": self.a, "e": "luis@admin-a.com"}, "ana@admin-a.com")
        nuevo = nuevo["data"]["createCompanyUser"]
        self.assertTrue(nuevo["isActive"])
        dup = self.gql(alta, {"c": self.a, "e": "LUIS@admin-a.com"}, "ana@admin-a.com")
        self.assertEqual(self.codigo(dup), "EMAIL_ALREADY_EXISTS")

        baja = "mutation($id: ID!) { deactivateCompanyUser(id: $id) { id isActive } }"
        r = self.gql(baja, {"id": nuevo["id"]}, "ana@admin-a.com")
        self.assertFalse(r["data"]["deactivateCompanyUser"]["isActive"])
        filas = self.gql(self.USUARIOS, {"c": self.a}, "ana@admin-a.com")["data"]["companyUsers"]
        self.assertIn(nuevo["id"], [f["id"] for f in filas if not f["isActive"]], "la fila sigue")

    def test_no_se_desactiva_al_administrador_principal(self):
        r = self.gql("mutation($id: ID!) { deactivateCompanyUser(id: $id) { id } }",
                     {"id": self.admin}, "ana@admin-a.com")
        self.assertEqual(self.codigo(r), "VALIDATION_ERROR")

    def test_cuenta_con_clabe_invalida(self):
        r = self.gql("""mutation($c: ID!) { createAccount(input: { companyId: $c, accountType: DEBIT,
            name: "Banco X", clabe: "123" }) { id } }""", {"c": self.a}, "ana@admin-a.com")
        self.assertEqual(self.codigo(r), "VALIDATION_ERROR")

    def test_conceptos_de_una_cuenta_requieren_token(self):
        cuenta = self.gql("""mutation($c: ID!) { createAccount(input: { companyId: $c, accountType: CASH,
            name: "Caja Admin" }) { id } }""", {"c": self.a}, "ana@admin-a.com")["data"]["createAccount"]["id"]
        q = "query($id: ID!) { accountConcepts(accountId: $id) { id } }"
        self.assertEqual(self.codigo(self.gql(q, {"id": cuenta})), "UNAUTHENTICATED")
        self.assertEqual(self.gql(q, {"id": cuenta}, "ana@admin-a.com")["data"]["accountConcepts"], [])
        self.assertEqual(self.codigo(self.gql(q, {"id": cuenta}, "beto@admin-b.com")), "COMPANY_MISMATCH")


if __name__ == "__main__":
    unittest.main()
