"""Prueba de integración PostgreSQL: seed de 5 granjeros.

Verifica los criterios de aceptación: existen exactamente 5 granjeros, con
usuarios y correos únicos, cada uno dueño de una sola finca, el seed es
idempotente, y las contraseñas son hashes Argon2id válidos (no texto plano,
con sal independiente por usuario).

Requiere una base PostgreSQL con el baseline aplicado y accesible vía
AGRODECIDE_PG_DSN o las variables PG*. El script scripts/run-db-tests.sh la
prepara desde cero.
"""

import os
import sys
import unittest

try:
    import psycopg
except ImportError:  # psycopg es opcional: sin él estas pruebas se saltan en vez de fallar
    raise unittest.SkipTest("psycopg no está instalado (pip install -r requirements-2.0.txt)")
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from backend import db  # noqa: E402
from database.seeds import seed_dev_farmers as seed  # noqa: E402

# Se comprueba una sola vez y con límite de tiempo: sin servidor PostgreSQL el
# módulo se salta en segundos en lugar de quedarse esperando en cada prueba.
try:
    psycopg.connect(db.dsn(), connect_timeout=2).close()
except psycopg.OperationalError as error:
    raise unittest.SkipTest(f"PostgreSQL no disponible: {error}")

USERNAMES = [f[0] for f in seed.FARMERS]


class PruebasSeedGranjeros(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.conn = db.connect()
        except psycopg.OperationalError as error:
            raise unittest.SkipTest(f"PostgreSQL no disponible: {error}")
        # Idempotencia: aplicar el seed dos veces
        seed.seed(cls.conn)
        seed.seed(cls.conn)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def _scalar(self, sql, args=()):
        with self.conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchone()[0]

    def test_existen_cinco_granjeros(self):
        n = self._scalar(
            "SELECT count(*) FROM iam.users WHERE username = ANY(%s)", (USERNAMES,)
        )
        self.assertEqual(n, 5)

    def test_usuarios_y_correos_unicos(self):
        usuarios = self._scalar(
            "SELECT count(DISTINCT username) FROM iam.users WHERE username = ANY(%s)", (USERNAMES,)
        )
        correos = self._scalar(
            "SELECT count(DISTINCT email) FROM iam.users WHERE username = ANY(%s)", (USERNAMES,)
        )
        self.assertEqual(usuarios, 5)
        self.assertEqual(correos, 5)

    def test_cada_granjero_una_finca(self):
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT u.username, count(fm.farm_id) "
                "FROM iam.users u JOIN farm.farm_members fm ON fm.user_id = u.user_id "
                "WHERE u.username = ANY(%s) GROUP BY u.username",
                (USERNAMES,),
            )
            por_granjero = dict(cur.fetchall())
        self.assertEqual(len(por_granjero), 5)
        for username in USERNAMES:
            self.assertEqual(por_granjero.get(username), 1, f"{username} debe poseer una finca")

    def test_idempotente_no_duplica(self):
        # Tras correr el seed dos veces en setUpClass, sigue habiendo 5 y una finca cada uno
        fincas = self._scalar(
            "SELECT count(*) FROM farm.farm_members fm JOIN iam.users u ON u.user_id=fm.user_id "
            "WHERE u.username = ANY(%s)", (USERNAMES,)
        )
        self.assertEqual(fincas, 5)

    def test_hash_argon2id_valido(self):
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT username, password_hash FROM iam.users WHERE username = ANY(%s) ORDER BY username",
                (USERNAMES,),
            )
            filas = dict(cur.fetchall())
        ph = PasswordHasher()
        for username, h in filas.items():
            self.assertTrue(h.startswith("$argon2id$"), f"{username} no tiene hash Argon2id")
            self.assertNotEqual(h, seed.DEV_PASSWORD, "no debe guardarse texto plano")
            self.assertTrue(ph.verify(h, seed.DEV_PASSWORD))
            with self.assertRaises(VerifyMismatchError):
                ph.verify(h, "contrasena-incorrecta")
        # Misma contraseña -> hashes distintos (sal independiente)
        self.assertNotEqual(filas["farmer01"], filas["farmer02"])


if __name__ == "__main__":
    unittest.main()
