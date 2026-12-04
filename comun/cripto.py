"""Cifrado de datos personales a nivel de aplicación (Laboratorio 7, AES-256-GCM).

Lo usa el microservicio Clientes para guardar el correo cifrado en MySQL.
Necesita dos llaves:
CLAVE_DATOS: 32 bytes en base64 para cifrar.
CLAVE_INDICE: 32 bytes en base64 para el índice ciego (HMAC).
"""
import base64
import hashlib
import hmac
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


# ---------------------------------------------------------------- Llaves
def _clave(nombre: str) -> bytes:
    """Lee la llave desde Docker secrets o desde una variable de entorno."""
    ruta = os.getenv(f"{nombre}_FILE")
    valor = open(ruta).read().strip() if ruta else os.environ[nombre]
    return base64.b64decode(valor)


_aes = AESGCM(_clave("CLAVE_DATOS"))
_k_indice = _clave("CLAVE_INDICE")


class DatoAlterado(Exception):
    """Se lanza cuando un dato cifrado no pasa la verificación de integridad."""
    pass


# ---------------------------------------------------------------- Cifrado
def cifrar(texto: str, contexto: bytes = b"tiendaia") -> str:
    """Cifra con AES-256-GCM y devuelve base64(nonce + cifrado + etiqueta)."""
    nonce = os.urandom(12)
    return base64.b64encode(
        nonce + _aes.encrypt(nonce, texto.encode(), contexto)
    ).decode()


def descifrar(token: str, contexto: bytes = b"tiendaia") -> str:
    """Descifra el texto y detecta cualquier modificación."""
    crudo = base64.b64decode(token)
    try:
        return _aes.decrypt(crudo[:12], crudo[12:], contexto).decode()
    except InvalidTag:
        raise DatoAlterado(
            "El dato cifrado fue modificado o la clave es incorrecta"
        )


# ---------------------------------------------------------------- Índice ciego
def indice(texto: str) -> str:
    """Genera un HMAC-SHA256 determinista del correo normalizado."""
    return hmac.new(
        _k_indice,
        texto.strip().lower().encode(),
        hashlib.sha256
    ).hexdigest()
