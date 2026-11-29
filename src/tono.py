"""`/tono`: análisis de sentimiento (no consulta los libros)."""

from typing import Literal

from pydantic import BaseModel

from src.contexto import etiqueta
from src.llm import Claude


class Tono(BaseModel):
    """Salida estructurada."""

    sentimiento: Literal["positivo", "negativo", "neutro"]
    justificacion: str


def analizar(texto: str, claude: Claude, prompt: str = "tono") -> Tono:
    """Clasifica un texto; `prompt` permite comparar variantes zero, one y few-shot."""
    return claude.consultar(prompt, etiqueta("texto", texto), Tono)


def responder(texto: str, claude: Claude) -> str:
    """Mensaje para el usuario."""
    resultado = analizar(texto, claude)
    return (
        f'Análisis de sentimiento\n\nTexto analizado:\n"{texto}"\n\n'
        f"Sentimiento: {resultado.sentimiento.capitalize()}\n\n"
        f"Justificación: {resultado.justificacion}"
    )
