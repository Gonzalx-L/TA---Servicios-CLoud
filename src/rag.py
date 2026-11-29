"""`/pregunta`: respuesta usando solo los fragmentos recuperados."""

from typing import Literal

from pydantic import BaseModel

from src import mensajes
from src.citas import validar_citas
from src.contexto import construir_contexto, etiqueta
from src.esquemas import Fragmento
from src.llm import Claude


class SalidaRAG(BaseModel):
    """Estructura que debe devolver Claude."""

    estado: Literal["respondida", "sin_informacion", "fuera_de_alcance"]
    respuesta: str


def construir_mensaje(pregunta: str, fragmentos: list[Fragmento], bocadillo: bool) -> str:
    """Contexto y pregunta, con los fragmentos ya ordenados de más a menos relevante.

    Con `bocadillo`, la pregunta se anuncia antes y se repite después, y lo más relevante
    queda al final, cerca de ella (Berryman y Ziegler, cap. 6).
    """
    consulta = etiqueta("pregunta", pregunta)
    if not bocadillo:
        return f"{construir_contexto(fragmentos)}\n{consulta}"
    return f"{consulta}\n{construir_contexto(fragmentos[::-1])}\n{consulta}"


def responder(
    pregunta: str, fragmentos: list[Fragmento], claude: Claude, bocadillo: bool = False
) -> str:
    """Responde con citas; una respuesta sin citas respaldadas se descarta."""
    mensaje = construir_mensaje(pregunta, fragmentos, bocadillo)
    salida = claude.consultar("sistema", mensaje, SalidaRAG)
    if salida.estado == "fuera_de_alcance":
        return mensajes.FUERA_DE_ALCANCE
    if salida.estado != "respondida" or not validar_citas(salida.respuesta, fragmentos).validas:
        return mensajes.SIN_INFORMACION
    return salida.respuesta
