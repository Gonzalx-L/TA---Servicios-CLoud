"""Caché de respuestas en disco para no pagar dos veces la misma consulta."""

import hashlib
import json
import threading
import time
from pathlib import Path

_cerrojo = threading.Lock()


def clave(*partes: str) -> str:
    """Hash de todo lo que cambia la respuesta (comando, texto, modelo, prompts, índice)."""
    return hashlib.sha256(json.dumps(partes).encode()).hexdigest()


class Cache:
    """Archivo JSON con caducidad. Pensado para un solo proceso."""

    def __init__(self, ruta: Path, horas: float = 24):
        self.ruta = ruta
        self.segundos = horas * 3600

    def obtener(self, llave: str) -> str | None:
        """Respuesta guardada y vigente, o None."""
        entrada = self._leer().get(llave)
        if entrada and time.time() - entrada["creada"] < self.segundos:
            return entrada["mensaje"]
        return None

    def guardar(self, llave: str, mensaje: str) -> None:
        """Guarda una respuesta."""
        with _cerrojo:
            datos = self._leer()
            datos[llave] = {"mensaje": mensaje, "creada": time.time()}
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            temporal = self.ruta.with_suffix(".tmp")
            temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
            temporal.replace(self.ruta)

    def _leer(self) -> dict:
        if not self.ruta.exists():
            return {}
        return json.loads(self.ruta.read_text(encoding="utf-8"))
