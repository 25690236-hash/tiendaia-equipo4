import os
import statistics
import sys
import time
import uuid

import requests

GW = os.getenv("GATEWAY_URL", "https://localhost")
ETIQUETA = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 100
PAUSA = float(os.getenv("PAUSA_S", "0.15"))

sesion = requests.Session()
sesion.headers.update({"Authorization": f"Bearer {os.environ['TOKEN']}"})
tiempos = []

for i in range(N):
    correo = f"{ETIQUETA}-{uuid.uuid4().hex[:10]}@ejemplo.com"
    t = time.perf_counter()
    r = sesion.post(
        f"{GW}/api/clientes",
        timeout=10,
        json={"nombre": f"Medición {i}", "correo": correo}
    )
    tiempos.append((time.perf_counter() - t) * 1000)
    if r.status_code != 201:
        sys.exit(f"Error {r.status_code}: {r.text}")
    time.sleep(PAUSA)

tiempos.sort()
p95 = tiempos[int(0.95 * N) - 1]
print(
    f"{ETIQUETA}: N={N} "
    f"media={statistics.mean(tiempos):.1f} ms "
    f"p95={p95:.1f} ms"
)
