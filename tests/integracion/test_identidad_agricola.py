"""Pruebas de integración para la identidad agrícola v2.

Requiere PostgreSQL migrado y el seed de desarrollo:
  PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD
  AGRODECIDE_DEV_PASSWORD (opcional; coincide con el seed)
  AGRODECIDE_JWT_SECRET (mínimo 32 bytes)
"""
import os
import sys
import unittest

import psycopg

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from backend import db  # noqa: E402
from agrodecide.dominio import ErrorAPI  # noqa: E402
from agrodecide.identidad_agricola import IdentidadAgricola, TokensAgricolas  # noqa: E402
from agrodecide.seguridad import crear_hash_argon2  # noqa: E402


FARMERS = [
    ("farmer01", "farmer01@agrodecide.co"),
    ("farmer02", "farmer02@agrodecide.co"),
    ("farmer03", "farmer03@agrodecide.co"),
    ("farmer04", "farmer04@agrodecide.co"),
    ("farmer05", "farmer05@agrodecide.co"),
]


class PruebasIdentidadAgricola(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        secret = os.environ.get("AGRODECIDE_JWT_SECRET", "")
        if len(secret.encode("utf-8")) < 32:
            raise unittest.SkipTest("Defina AGRODECIDE_JWT_SECRET (mínimo 32 bytes).")
        cls.password = os.environ.get("AGRODECIDE_DEV_PASSWORD", "AgroDecide-dev-2026")
        cls.identity = IdentidadAgricola(
            db.dsn(), crear_hash_argon2(), TokensAgricolas(secret)
        )
        try:
            with db.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT count(*) FROM iam.users WHERE username LIKE 'farmer%'")
                    if cur.fetchone()[0] != 5:
                        raise unittest.SkipTest("Se requieren los cinco farmers del seed.")
        except psycopg.OperationalError as error:
            raise unittest.SkipTest(f"PostgreSQL no disponible: {error}") from error

    def _login(self, email):
        return self.identity.iniciar_sesion({
            "correo": email,
            "contrasena": self.password,
        })

    def test_login_y_perfil_de_los_cinco_farmers(self):
        for username, email in FARMERS:
            with self.subTest(username=username):
                token = self._login(email)["access_token"]
                user = self.identity.autenticar("Bearer " + token)
                self.assertEqual(user["username"], username)
                self.assertEqual(len(user["farms"]), 1)
                self.assertIn("agricultor", user["roles"])

    def test_contrasena_incorrecta_rechazada(self):
        with self.assertRaises(ErrorAPI) as caught:
            self.identity.iniciar_sesion({
                "correo": FARMERS[0][1],
                "contrasena": "incorrecta-no-valida-123",
            })
        self.assertEqual(caught.exception.estado, 401)

    def test_finca_propia_permitida(self):
        user = self.identity.autenticar(
            "Bearer " + self._login(FARMERS[0][1])["access_token"]
        )
        farm_id = user["farms"][0]["farm_id"]
        result = self.identity.exigir_acceso_finca(user, farm_id)
        self.assertEqual(result["farm_id"], farm_id)

    def test_finca_de_otro_agricultor_no_revelada(self):
        user_one = self.identity.autenticar(
            "Bearer " + self._login(FARMERS[0][1])["access_token"]
        )
        user_two = self.identity.autenticar(
            "Bearer " + self._login(FARMERS[1][1])["access_token"]
        )
        foreign_farm_id = user_two["farms"][0]["farm_id"]
        with self.assertRaises(ErrorAPI) as caught:
            self.identity.exigir_acceso_finca(user_one, foreign_farm_id)
        self.assertEqual(caught.exception.estado, 404)

    def test_token_no_valido_rechazado(self):
        with self.assertRaises(ErrorAPI) as caught:
            self.identity.autenticar("Bearer token-invalido")
        self.assertEqual(caught.exception.estado, 401)


if __name__ == "__main__":
    unittest.main()
