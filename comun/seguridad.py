"""Verificacion de API Keys entre servicios (Laboratorio 6)."""

import os
import time

import requests
from fastapi import Header, HTTPException, Request


AUTH_URL = os.getenv("AUTH_URL", "http://auth:8000")
TIEMPO_ESPERA = 3
TTL = 60

_cache: dict[str, tuple[str, float]] = {}
sesion = requests.Session()


def requiere_servicio(
    request: Request,
    x_api_key: str | None = Header(default=None),
):
    """Valida la API Key con Auth y cachea el resultado durante 60 segundos."""

    if request.url.path == "/health":
        return None

    if not x_api_key:
        raise HTTPException(401, "API Key requerida")

    servicio, expira = _cache.get(x_api_key, (None, 0))

    if time.time() > expira:
        respuesta = sesion.get(
            f"{AUTH_URL}/auth/validar-clave",
            headers={"x-api-key": x_api_key},
            timeout=TIEMPO_ESPERA,
        )

        if respuesta.status_code != 200:
            raise HTTPException(403, "API Key inválida")

        servicio = respuesta.json()["servicio"]
        _cache[x_api_key] = (servicio, time.time() + TTL)

    return servicio