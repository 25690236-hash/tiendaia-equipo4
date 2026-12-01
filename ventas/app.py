"""Microservicio Ventas de TiendaIA - Laboratorio 6."""

import json
import os
from datetime import date

import redis
import requests
from eventos import publicar
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from seguridad import requiere_servicio


r = redis.Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    decode_responses=True,
)

CLIENTES_URL = os.getenv("CLIENTES_URL", "http://clientes:8000")
PRODUCTOS_URL = os.getenv("PRODUCTOS_URL", "http://productos:8000")
TIEMPO_ESPERA = 5
sesion = requests.Session()

app = FastAPI(
    title="TiendaIA - Ventas",
    dependencies=[Depends(requiere_servicio)],
)


class VentaIn(BaseModel):
    cliente_id: int = Field(gt=0)
    producto_id: int = Field(gt=0)
    cantidad: int = Field(gt=0, le=1000)
    fecha: date | None = None


def consultar(url: str):
    """Consulta otro microservicio por HTTP."""
    respuesta = sesion.get(url, timeout=TIEMPO_ESPERA)

    if respuesta.status_code == 404:
        return None

    respuesta.raise_for_status()
    return respuesta.json()


@app.get("/health")
def salud():
    return {
        "servicio": "ventas",
        "status": "ok",
        "redis": r.ping(),
    }


@app.post("/ventas", status_code=201)
def crear(v: VentaIn):
    """Registra una venta y publica su evento en RabbitMQ."""

    if consultar(f"{CLIENTES_URL}/clientes/{v.cliente_id}") is None:
        raise HTTPException(422, "El cliente no existe")

    producto = consultar(f"{PRODUCTOS_URL}/productos/{v.producto_id}")

    if producto is None:
        raise HTTPException(422, "El producto no existe")

    venta_id = r.incr("venta:siguiente_id")
    venta = {
        "id": venta_id,
        **v.model_dump(mode="json"),
        "fecha": (v.fecha or date.today()).isoformat(),
        "precio": producto["precio"],
        "total": round(producto["precio"] * v.cantidad, 2),
    }

    r.set(f"venta:{venta_id}", json.dumps(venta))
    r.rpush("ventas", venta_id)
    venta["evento_publicado"] = publicar("venta.creada", venta)

    return venta


@app.get("/ventas")
def listar():
    """Devuelve todas las ventas en orden de registro."""
    ids = r.lrange("ventas", 0, -1)

    if not ids:
        return []

    return [
        json.loads(venta)
        for venta in r.mget([f"venta:{venta_id}" for venta_id in ids])
        if venta
    ]


@app.get("/ventas/{venta_id}")
def obtener(venta_id: int):
    """Devuelve una venta por su ID."""
    venta = r.get(f"venta:{venta_id}")

    if venta is None:
        raise HTTPException(404, "Venta no encontrada")

    return json.loads(venta)


@app.delete("/ventas/{venta_id}", status_code=204)
def eliminar(venta_id: int):
    """Elimina una venta."""
    if r.delete(f"venta:{venta_id}") == 0:
        raise HTTPException(404, "Venta no encontrada")

    r.lrem("ventas", 0, venta_id)