"""Identidad agrícola para AgroDecide API v2.

Aísla los JWT agrícolas de los tokens del prototipo /api/v1 y resuelve
autorización de fincas desde iam.users y farm.farm_members.
"""
import base64
import hashlib
import hmac
import json
import re
import time

import psycopg

from .dominio import ErrorAPI, validar_credenciales


ISSUER = "agrodecide-agricultural"
AUDIENCE = "agrodecide-agricultural-api"
TOKEN_TTL_SECONDS = 900


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class TokensAgricolas:
    """JWT HS256 con issuer/audience exclusivos de la API agrícola."""

    _HEADER = _b64encode(json.dumps(
        {"alg": "HS256", "typ": "JWT"}, separators=(",", ":")
    ).encode("utf-8"))

    def __init__(self, secret: str, ttl: int = TOKEN_TTL_SECONDS):
        if not isinstance(secret, str) or len(secret.encode("utf-8")) < 32:
            raise ValueError("AGRODECIDE_JWT_SECRET requiere al menos 32 bytes.")
        if not isinstance(ttl, int) or ttl < 60:
            raise ValueError("La vigencia del token debe ser de al menos 60 segundos.")
        self._secret = secret.encode("utf-8")
        self._ttl = ttl

    def _signature(self, message: str) -> str:
        digest = hmac.digest(self._secret, message.encode("ascii"), hashlib.sha256)
        return _b64encode(digest)

    def emitir(self, user_id: int) -> dict:
        now = int(time.time())
        payload = _b64encode(json.dumps({
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": str(user_id),
            "iat": now,
            "exp": now + self._ttl,
            "token_use": "agricultural_access",
        }, separators=(",", ":")).encode("utf-8"))
        message = self._HEADER + "." + payload
        return {
            "access_token": message + "." + self._signature(message),
            "token_type": "Bearer",
            "expires_in": self._ttl,
        }

    def validar(self, authorization: str) -> int:
        try:
            scheme, token = authorization.split()
            if scheme.lower() != "bearer" or len(token) > 2048:
                raise ValueError
            header, payload, signature = token.split(".")
            message = header + "." + payload
            if header != self._HEADER or not hmac.compare_digest(
                signature, self._signature(message)
            ):
                raise ValueError
            claims = json.loads(_b64decode(payload))
            now = int(time.time())
            if (claims.get("iss") != ISSUER or claims.get("aud") != AUDIENCE
                    or claims.get("token_use") != "agricultural_access"
                    or not isinstance(claims.get("iat"), int)
                    or not isinstance(claims.get("exp"), int)
                    or not claims["iat"] <= now < claims["exp"]):
                raise ValueError
            subject = claims["sub"]
            if not isinstance(subject, str) or not re.fullmatch(r"[1-9][0-9]*", subject):
                raise ValueError
            return int(subject)
        except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError):
            raise ErrorAPI(
                401, "token_invalido", "Se requiere un token agrícola válido."
            ) from None


class IdentidadAgricola:
    """Autenticación y resolución de permisos contra el modelo IAM agrícola."""

    def __init__(self, dsn: str, contrasenas, tokens: TokensAgricolas):
        self._dsn = dsn
        self._contrasenas = contrasenas
        self._tokens = tokens
        self._hash_ficticio = contrasenas.generar("valor sin cuenta agrícola asociada")

    def _connect(self):
        return psycopg.connect(self._dsn)

    def iniciar_sesion(self, datos: dict) -> dict:
        correo, contrasena = validar_credenciales(datos)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, username, email, full_name, password_hash, is_active
                FROM iam.users
                WHERE lower(email) = lower(%s)
                """,
                (correo,),
            )
            row = cur.fetchone()
            stored_hash = row[4] if row else self._hash_ficticio
            valid = self._contrasenas.verificar(contrasena, stored_hash)
            if row is None or not row[5] or not valid:
                raise ErrorAPI(
                    401, "credenciales_invalidas",
                    "El correo o la contraseña es incorrecto."
                )
            cur.execute(
                "UPDATE iam.users SET last_login_at = now(), updated_at = now() "
                "WHERE user_id = %s",
                (row[0],),
            )
        return self._tokens.emitir(row[0])

    def autenticar(self, authorization: str) -> dict:
        user_id = self._tokens.validar(authorization)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, username, email, full_name, is_active
                FROM iam.users
                WHERE user_id = %s
                """,
                (user_id,),
            )
            row = cur.fetchone()
            if row is None or not row[4]:
                raise ErrorAPI(401, "token_invalido", "La cuenta no está disponible.")
            cur.execute(
                """
                SELECT r.role_name
                FROM iam.user_roles ur
                JOIN iam.roles r ON r.role_id = ur.role_id
                WHERE ur.user_id = %s
                ORDER BY r.role_name
                """,
                (user_id,),
            )
            roles = [item[0] for item in cur.fetchall()]
            cur.execute(
                """
                SELECT f.farm_id, f.farm_name, fm.role_id, r.role_name
                FROM farm.farm_members fm
                JOIN farm.farms f ON f.farm_id = fm.farm_id
                LEFT JOIN iam.roles r ON r.role_id = fm.role_id
                WHERE fm.user_id = %s
                ORDER BY f.farm_id
                """,
                (user_id,),
            )
            farms = [
                {
                    "farm_id": item[0],
                    "farm_name": item[1],
                    "membership_role_id": item[2],
                    "membership_role": item[3],
                }
                for item in cur.fetchall()
            ]
        return {
            "user_id": row[0],
            "username": row[1],
            "email": row[2],
            "full_name": row[3],
            "roles": roles,
            "farms": farms,
        }

    @staticmethod
    def autorizar(usuario: dict, *roles_permitidos: str) -> None:
        """Exige un rol de la cuenta resuelto en el servidor, no del cliente."""
        roles = set(usuario.get("roles", []))
        if not roles.intersection(roles_permitidos):
            raise ErrorAPI(403, "permiso_insuficiente",
                           "El rol no tiene permiso para esta operación.")

    @staticmethod
    def exigir_escritura(usuario: dict) -> None:
        """El consultor es de solo lectura; no basta con pertenecer a una finca."""
        roles = set(usuario.get("roles", []))
        if "consultor" in roles or not roles.intersection({"agricultor", "administrador"}):
            raise ErrorAPI(403, "permiso_insuficiente",
                           "No tienes permiso de escritura con este rol.")

    def exigir_acceso_finca(self, usuario: dict, farm_id: int) -> dict:
        if type(farm_id) is not int or farm_id < 1:
            raise ErrorAPI(400, "finca_invalida", "farm_id debe ser un entero positivo.")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT f.farm_id, f.farm_name, fm.role_id, r.role_name
                FROM farm.farm_members fm
                JOIN farm.farms f ON f.farm_id = fm.farm_id
                LEFT JOIN iam.roles r ON r.role_id = fm.role_id
                WHERE fm.user_id = %s AND fm.farm_id = %s
                """,
                (usuario["user_id"], farm_id),
            )
            row = cur.fetchone()
        if row is None:
            # No revelar si la finca existe para otro agricultor.
            raise ErrorAPI(404, "finca_no_encontrada", "La finca solicitada no existe.")
        return {
            "farm_id": row[0],
            "farm_name": row[1],
            "membership_role_id": row[2],
            "membership_role": row[3],
        }
