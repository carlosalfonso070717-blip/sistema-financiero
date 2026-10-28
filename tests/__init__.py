"""Entorno de las pruebas: base SQLite temporal y un secreto solo para pruebas.

Se configura aquí, antes de importar la aplicación, para que todas las pruebas
compartan la misma base temporal y ninguna toque financial.db.
"""
import atexit
import os
import shutil
import tempfile

_tmp = tempfile.mkdtemp(prefix="sistema-financiero-tests-")
atexit.register(shutil.rmtree, _tmp, ignore_errors=True)

os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_tmp, 'pruebas.db')}"
os.environ["JWT_SECRET"] = "secreto-solo-para-pruebas"

# Los rechazos esperados (sin token, cuenta ajena…) no ensucian la salida de las pruebas.
import logging  # noqa: E402

logging.getLogger("strawberry.execution").setLevel(logging.CRITICAL)
