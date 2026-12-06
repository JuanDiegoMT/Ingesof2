"""Arranque de la API agrícola v2 para contenedores.

El servidor del backend escucha por defecto en 127.0.0.1, dirección que NO es
accesible desde fuera del contenedor. Este arranque sirve la misma aplicación
WSGI en 0.0.0.0 para que Docker pueda exponer el puerto.
"""
import os
import sys
from wsgiref.simple_server import make_server

# Asegura que la raíz del proyecto esté en la ruta de importación, sin importar
# desde dónde se invoque el script.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agrodecide.v2 import crear_app


def main():
    puerto = int(os.environ.get("PORT", "8001"))
    app = crear_app()
    with make_server("0.0.0.0", puerto, app) as servidor:
        print(f"API AgroDecide escuchando en 0.0.0.0:{puerto}", flush=True)
        servidor.serve_forever()


if __name__ == "__main__":
    main()
