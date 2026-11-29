"""Control de acceso por invitación y límite diario de consultas."""

import hmac
import json
import threading
from collections.abc import Callable
from datetime import date
from pathlib import Path


class ControlAcceso:
    """Usuarios autorizados y consumo diario, guardados en un archivo JSON.

    Pensado para un solo proceso del servicio.
    """

    def __init__(
        self,
        ruta: Path,
        codigo: str,
        limite: int,
        permitidos: frozenset[str] = frozenset(),
        hoy: Callable[[], date] = date.today,
    ):
        self.ruta = ruta
        self.codigo = codigo
        self.limite = limite
        self.permitidos = permitidos
        self.hoy = hoy
        self._cerrojo = threading.Lock()

    def autorizado(self, usuario: str) -> bool:
        """Indica si el usuario está en la lista permitida."""
        return usuario in self.permitidos or usuario in self._leer()["usuarios"]

    def registrar(self, usuario: str, codigo: str) -> bool:
        """Autoriza al usuario si el código es correcto. Sin código configurado, nadie entra."""
        if not self.codigo or not hmac.compare_digest(codigo.encode(), self.codigo.encode()):
            return False
        with self._cerrojo:
            estado = self._leer()
            if usuario not in estado["usuarios"]:
                estado["usuarios"].append(usuario)
                self._guardar(estado)
        return True

    def reservar(self, usuario: str) -> int | None:
        """Descuenta una consulta. Devuelve las usadas hoy, o None si ya no quedan."""
        with self._cerrojo:
            estado = self._leer()
            usadas = estado["consumo"].get(usuario, 0)
            if usadas >= self.limite:
                return None
            estado["consumo"][usuario] = usadas + 1
            self._guardar(estado)
            return usadas + 1

    def devolver(self, usuario: str) -> None:
        """Reintegra una consulta que falló por culpa del servicio."""
        with self._cerrojo:
            estado = self._leer()
            if estado["consumo"].get(usuario, 0) > 0:
                estado["consumo"][usuario] -= 1
                self._guardar(estado)

    def _leer(self) -> dict:
        estado = {"usuarios": [], "fecha": "", "consumo": {}}
        if self.ruta.exists():
            estado = json.loads(self.ruta.read_text(encoding="utf-8"))
        fecha = self.hoy().isoformat()
        if estado["fecha"] != fecha:
            estado["fecha"], estado["consumo"] = fecha, {}
        return estado

    def _guardar(self, estado: dict) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_suffix(".tmp")
        temporal.write_text(json.dumps(estado), encoding="utf-8")
        temporal.replace(self.ruta)
