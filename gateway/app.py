"""API Gateway de TiendaIA: enrutamiento, autorización y auditoría."""

import json
import os
from datetime import datetime, timezone

import jwt
import requests
from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse


RUTAS = {
    "clientes": os.getenv("CLIENTES_URL", "http://clientes:8000"),
    "productos": os.getenv("PRODUCTOS_URL", "http://productos:8000"),
    "ventas": os.getenv("VENTAS_URL", "http://ventas:8000"),
    "ia": os.getenv("IA_URL", "http://ia:8000"),
    "notificaciones": os.getenv("NOTIF_URL", "http://notificaciones:8000"),
    "imagenes": os.getenv("IMAGENES_URL", "http://imagenes:8000"),
    "auth": os.getenv("AUTH_URL", "http://auth:8000"),
}

JWT_SECRET = os.getenv("JWT_SECRET", "")
API_KEY = os.getenv("API_KEY", "")

# Estas rutas pueden recibirse sin JWT en el Gateway.
# Auth aplica su propia autorización a los endpoints protegidos.
PUBLICO = {
    ("GET", "productos"),
    ("GET", "imagenes"),
    ("POST", "auth"),
}

PERMISOS = {
    ("GET", "clientes"): {"vendedor", "analista"},
    ("POST", "clientes"): {"vendedor"},
    ("PUT", "clientes"): {"vendedor"},
    ("GET", "ventas"): {"vendedor", "analista"},
    ("POST", "ventas"): {"vendedor"},
    ("GET", "ia"): {"analista"},
    ("POST", "ia"): {"analista"},
    ("GET", "notificaciones"): {"vendedor"},
}

app = FastAPI(title="TiendaIA - API Gateway")

origenes = [
    origen.strip()
    for origen in os.getenv("CORS_ORIGINS", "*").split(",")
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origenes,
    allow_methods=["*"],
    allow_headers=["*"],
)

sesion = requests.Session()
TIEMPO_ESPERA = 60
TIEMPO_SALUD = 3


def autorizar(
    metodo: str,
    servicio: str,
    ruta: str,
    cabecera_auth: str | None,
):
    """Comprueba el JWT y los permisos para una petición."""

    if (metodo, servicio) in PUBLICO:
        return "anonimo", None

    if not JWT_SECRET:
        return None, JSONResponse(
            {"detail": "JWT_SECRET no está configurado"},
            status_code=503,
        )

    if not cabecera_auth or not cabecera_auth.lower().startswith("bearer "):
        return None, JSONResponse(
            {"detail": "Token requerido"},
            status_code=401,
        )

    try:
        datos = jwt.decode(
            cabecera_auth[7:],
            JWT_SECRET,
            algorithms=["HS256"],
        )
    except jwt.PyJWTError:
        return None, JSONResponse(
            {"detail": "Token inválido o expirado"},
            status_code=401,
        )

    roles = set(datos.get("roles", []))
    permitidos = PERMISOS.get((metodo, servicio), set())

    if servicio == "ia" and ruta.startswith("train"):
        permitidos = set()

    if "admin" in roles or roles.intersection(permitidos):
        usuario = datos.get("sub") or datos.get("usuario") or "desconocido"
        return usuario, None

    return None, JSONResponse(
        {"detail": "Permiso insuficiente"},
        status_code=403,
    )


def auditar(usuario: str | None, metodo: str, servicio: str, ruta: str, codigo: int):
    """Imprime un evento JSON sin incluir tokens ni contraseñas."""

    evento = {
        "fecha": datetime.now(timezone.utc).isoformat(),
        "usuario": usuario,
        "metodo": metodo,
        "ruta": f"{servicio}/{ruta}" if ruta else servicio,
        "codigo": codigo,
    }
    print(json.dumps(evento, ensure_ascii=False), flush=True)


@app.get("/health")
async def salud():
    """Devuelve el estado del Gateway y de los microservicios."""

    estados = {}

    for nombre, url in RUTAS.items():
        try:
            respuesta = await run_in_threadpool(
                sesion.get,
                f"{url}/health",
                timeout=TIEMPO_SALUD,
            )
            estados[nombre] = respuesta.status_code == 200
        except requests.RequestException:
            estados[nombre] = False

    return {"gateway": "ok", "servicios": estados}


@app.api_route("/api/{svc}", methods=["GET", "POST"])
@app.api_route(
    "/api/{svc}/{ruta:path}",
    methods=["GET", "POST", "PUT", "DELETE"],
)
async def proxy(svc: str, req: Request, ruta: str = ""):
    """Reenvía la petición al microservicio correspondiente."""

    if svc not in RUTAS:
        auditar(None, req.method, svc, ruta, 404)
        return Response(status_code=404)

    usuario, error = autorizar(
        req.method,
        svc,
        ruta,
        req.headers.get("authorization"),
    )

    if error:
        auditar(usuario, req.method, svc, ruta, error.status_code)
        return error

    cabeceras = {
        "content-type": req.headers.get("content-type", "application/json"),
        "x-api-key": API_KEY,
        "x-usuario": usuario or "anonimo",
    }

    # Auth valida el JWT en sus propios endpoints protegidos.
    if svc == "auth" and req.headers.get("authorization"):
        cabeceras["authorization"] = req.headers["authorization"]

    destino = f"{RUTAS[svc]}/{svc}"
    if ruta:
        destino += f"/{ruta}"

    try:
        respuesta = await run_in_threadpool(
            sesion.request,
            req.method,
            destino,
            params=list(req.query_params.multi_items()),
            data=await req.body(),
            headers=cabeceras,
            timeout=TIEMPO_ESPERA,
            allow_redirects=False,
        )
    except requests.RequestException:
        auditar(usuario, req.method, svc, ruta, 502)
        return JSONResponse(
            {"detail": "No se pudo contactar al servicio"},
            status_code=502,
        )

    auditar(usuario, req.method, svc, ruta, respuesta.status_code)
    return Response(
        content=respuesta.content,
        status_code=respuesta.status_code,
        media_type=respuesta.headers.get("content-type"),
    )