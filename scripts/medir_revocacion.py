import getpass
import time

import requests


BASE = "http://localhost:8080"
VENTA = {
    "cliente_id": 1,
    "producto_id": 1,
    "cantidad": 1,
}

token_vendedor = getpass.getpass("Pega el JWT del vendedor: ")
token_admin = getpass.getpass("Pega el JWT del admin: ")

headers_vendedor = {"Authorization": f"Bearer {token_vendedor}"}
headers_admin = {"Authorization": f"Bearer {token_admin}"}


def registrar_venta():
    return requests.post(
        f"{BASE}/api/ventas",
        headers=headers_vendedor,
        json=VENTA,
        timeout=15,
    )


respuesta = registrar_venta()
print(f"Venta inicial: HTTP {respuesta.status_code}")

if respuesta.status_code != 201:
    print("La venta inicial falló; no se revocó la clave.")
    print(respuesta.text)
    raise SystemExit(1)

fin_calentamiento = time.time() + 15
while time.time() < fin_calentamiento:
    time.sleep(5)
    respuesta = registrar_venta()
    print(f"Antes de revocar: HTTP {respuesta.status_code}")

    if respuesta.status_code != 201:
        print("Una venta falló antes de revocar; se detiene la medición.")
        print(respuesta.text)
        raise SystemExit(1)

inicio = time.time()
revocacion = requests.delete(
    f"{BASE}/api/auth/servicios/ventas",
    headers=headers_admin,
    timeout=15,
)
print(f"Revocación: HTTP {revocacion.status_code}")

if revocacion.status_code != 204:
    print("No se pudo revocar la clave; no continúa la medición.")
    print(revocacion.text)
    raise SystemExit(1)

while True:
    time.sleep(5)
    respuesta = registrar_venta()
    transcurrido = time.time() - inicio
    print(f"+{transcurrido:.1f} s: HTTP {respuesta.status_code}")

    if respuesta.status_code != 201:
        print(f"Primer fallo: HTTP {respuesta.status_code}")
        print(f"Tiempo desde la revocación: {transcurrido:.1f} segundos")
        break
