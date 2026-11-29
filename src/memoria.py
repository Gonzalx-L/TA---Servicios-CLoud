"""Memoria conversacional: convierte una pregunta de seguimiento en una completa.

La conversación la guarda el navegador y llega con cada consulta; el servicio no la almacena.
Después la búsqueda y las citas funcionan igual, así que el alcance sigue cerrado.
"""

import anthropic
from pydantic import BaseModel

from src.config import Config
from src.contexto import etiqueta
from src.esquemas import Turno
from src.llm import Claude, NoDisponible
from src.registro import registrar


class Consulta(BaseModel):
    """Salida estructurada."""

    consulta: str


def construir_mensaje(texto: str, historial: list[Turno]) -> str:
    """Historial y mensaje nuevo, delimitados como datos."""
    turnos = "\n".join(
        f"<turno>{etiqueta('usuario', t.pregunta)}{etiqueta('asistente', t.respuesta)}</turno>"
        for t in historial
    )
    return f"<historial>\n{turnos}\n</historial>\n{etiqueta('mensaje', texto)}"


def reformular(texto: str, historial: list[Turno], config: Config, usuario: str) -> str:
    """Devuelve el mensaje entendible por sí solo y registra el costo de la llamada."""
    if not config.clave_api:
        raise NoDisponible("Falta ANTHROPIC_API_KEY")
    claude = Claude(anthropic.Anthropic(api_key=config.clave_api, timeout=90), config.modelo)
    salida = claude.consultar("memoria", construir_mensaje(texto, historial), Consulta)
    consulta = salida.consulta.strip()[:4096] or texto
    registrar(
        config.ruta_registro,
        usuario,
        "memoria",
        consulta,
        num_fragmentos=0,
        relevancia_maxima=None,
        tokens_prompt=claude.tokens_prompt,
        tokens_respuesta=claude.tokens_respuesta,
        costo_usd=None if claude.costo_usd is None else round(claude.costo_usd, 6),
        latencia_busqueda_ms=0,
        latencia_api_ms=claude.latencia_ms,
        latencia_total_ms=claude.latencia_ms,
        citas=[],
        desde_cache=False,
    )
    return consulta
