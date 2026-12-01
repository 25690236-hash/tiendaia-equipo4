import getpass
import sys

import requests


BASE = "http://localhost:8080"
SERVICIO_PRUEBA = "prueba-paso5"

token_vendedor = getpass.getpass("JWT del vendedor: ")
token_admin = getpass.getpass("JWT del admin: ")

headers_vendedor = {"Authorization": f"Bearer {token_vendedor}"}
headers_admin = {"Authorization": f"Bearer {token_admin}"}


def mostrar_resultado(nombre, respuesta, esperado):
    resultado = "OK" if respuesta.status_code == esperado else "FALLO"
    print(f"{nombre}: HTTP {respuesta.status_code} (esperado {esperado}) - {resultado}")


try:
    creada = requests.post(
        f"{BASE}/api/auth/servicios",
        headers=headers_admin,
        json={"servicio": SERVICIO_PRUEBA},
        timeout=15,
    )
except requests.RequestException as error:
    print(f"No se pudo conectar al Gateway: {error}")
    sys.exit(1)

mostrar_resultado("Crear servicio temporal", creada, 201)
if creada.status_code != 201:
    print("No continúo con las pruebas.")
    sys.exit(1)

vendedor = requests.delete(
    f"{BASE}/api/auth/servicios/{SERVICIO_PRUEBA}",
    headers=headers_vendedor,
    timeout=15,
)
mostrar_resultado("Vendedor intenta revocar", vendedor, 403)

admin = requests.delete(
    f"{BASE}/api/auth/servicios/{SERVICIO_PRUEBA}",
    headers=headers_admin,
    timeout=15,
)
mostrar_resultado("Admin revoca servicio", admin, 204)

inexistente = requests.delete(
    f"{BASE}/api/auth/servicios/no-existe-paso5",
    headers=headers_admin,
    timeout=15,
)
mostrar_resultado("Admin revoca servicio inexistente", inexistente, 404)
