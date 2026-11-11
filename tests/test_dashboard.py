"""El dashboard se sirve desde el mismo origen y consume generalBalance.

Ejecutar desde la raíz del proyecto:
    python -m unittest tests.test_dashboard -v
"""
import re
import unittest

from fastapi.testclient import TestClient

from app.main import app


class DashboardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_se_sirve_en_dashboard(self):
        r = self.client.get("/dashboard/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Dashboard financiero", r.text)
        for archivo in ("styles.css", "app.js"):
            self.assertEqual(self.client.get(f"/dashboard/{archivo}").status_code, 200)

    def test_redirige_sin_diagonal(self):
        r = self.client.get("/dashboard", follow_redirects=False)
        self.assertIn(r.status_code, (301, 302, 307, 308))
        self.assertTrue(r.headers["location"].endswith("/dashboard/"))

    def test_el_cliente_lee_generalbalance_con_bearer(self):
        js = self.client.get("/dashboard/app.js").text
        self.assertIn("generalBalance(fromDate: $from, toDate: $to)", js)
        self.assertIn("Authorization = `Bearer ${token}`", js)
        self.assertIn("sessionStorage", js)
        # La identidad sale del token: el cliente no manda actorCompanyUserId.
        self.assertNotIn("actorCompanyUserId", js)

    def test_no_hay_indicadores_ni_secretos_en_el_cliente(self):
        html = self.client.get("/dashboard/").text
        js = self.client.get("/dashboard/app.js").text
        # Ningún importe fijo en el HTML: los valores llegan del API.
        self.assertIsNone(re.search(r"\d[\d,]*\.\d{2}", html))
        for texto in (html, js):
            self.assertNotIn("JWT_SECRET", texto)
            self.assertNotIn("secreto-solo-para-pruebas", texto)


if __name__ == "__main__":
    unittest.main()
