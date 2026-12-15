"""La autorización HTTP debe ocurrir antes de ejecutar cualquier escritura."""
import io
import json
import unittest
from unittest.mock import Mock, patch
from wsgiref.util import setup_testing_defaults

from agrodecide.dominio import ErrorAPI
from agrodecide.identidad_agricola import IdentidadAgricola
from agrodecide.v2 import ControladorAgricolaHTTP


class PruebasAutorizacionV2(unittest.TestCase):
    route = "/api/v2/farms/1/deployments/1/observations"

    def setUp(self):
        self.identity = Mock(spec=IdentidadAgricola)
        self.identity.exigir_escritura.side_effect = IdentidadAgricola.exigir_escritura
        self.identity.autenticar.return_value = {"user_id": 1, "roles": ["consultor"]}
        self.identity.iniciar_sesion.return_value = {"access_token": "token-de-prueba"}
        self.app = ControladorAgricolaHTTP(self.identity, "dsn-no-utilizado")

    def request(self, method, path=None):
        env = {}
        setup_testing_defaults(env)
        raw = b'{}'
        env.update(REQUEST_METHOD=method, PATH_INFO=path or self.route,
                   CONTENT_LENGTH=str(len(raw)), CONTENT_TYPE="application/json",
                   HTTP_AUTHORIZATION="Bearer prueba", **{"wsgi.input": io.BytesIO(raw)})
        result = {}

        def start_response(status, headers, exc_info=None):
            result["status"] = int(status.split()[0])

        raw = b"".join(self.app(env, start_response))
        return result["status"], json.loads(raw) if raw else None

    @patch("agrodecide.v2.handle_iot")
    def test_consultor_bloqueado_antes_del_handler(self, handler):
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            with self.subTest(method=method):
                status, data = self.request(method)
                self.assertEqual(status, 403)
                self.assertEqual(data["error"]["codigo"], "permiso_insuficiente")
        handler.assert_not_called()

    @patch("agrodecide.v2.handle_iot", return_value=(200, {"items": []}))
    def test_consultor_puede_leer(self, handler):
        status, _ = self.request("GET")
        self.assertEqual(status, 200)
        handler.assert_called_once()

    @patch("agrodecide.v2.handle_iot", return_value=(201, {"observation_id": 1}))
    def test_agricultor_puede_escribir(self, handler):
        self.identity.autenticar.return_value["roles"] = ["agricultor"]
        status, _ = self.request("POST")
        self.assertEqual(status, 201)
        handler.assert_called_once()

    @patch("agrodecide.v2.handle_iot")
    def test_sin_identidad_recibe_401_antes_del_handler(self, handler):
        self.identity.autenticar.side_effect = ErrorAPI(401, "token_invalido", "Token requerido")
        status, _ = self.request("POST")
        self.assertEqual(status, 401)
        handler.assert_not_called()

    def test_login_y_preflight_no_exigen_rol(self):
        self.assertEqual(self.request("POST", "/api/v2/auth/login")[0], 200)
        self.assertEqual(self.request("OPTIONS")[0], 204)
        self.identity.autenticar.assert_not_called()
        self.identity.exigir_escritura.assert_not_called()

    def test_denegacion_por_defecto_y_consultor_con_otro_rol(self):
        for roles in ([], ["desconocido"], ["agricultor", "consultor"]):
            with self.subTest(roles=roles), self.assertRaises(ErrorAPI) as error:
                IdentidadAgricola.exigir_escritura({"roles": roles})
            self.assertEqual(error.exception.estado, 403)
