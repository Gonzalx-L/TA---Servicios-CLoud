"""`/glosario`: extracción de términos y definiciones en JSON."""

from pydantic import BaseModel

from src import mensajes
from src.contexto import con_cita_valida, construir_contexto, etiqueta, fuentes
from src.esquemas import Fragmento
from src.llm import Claude


class Termino(BaseModel):
    """Término, definición y cita."""

    termino: str
    definicion: str
    cita: str


class Glosario(BaseModel):
    """Salida estructurada."""

    terminos: list[Termino]


def responder(tema: str, fragmentos: list[Fragmento], claude: Claude) -> str:
    """Solo muestra los términos con cita respaldada."""
    mensaje = f"{construir_contexto(fragmentos)}\n{etiqueta('tema', tema)}"
    salida = claude.consultar("glosario", mensaje, Glosario)
    terminos = con_cita_valida(salida.terminos, fragmentos)[:8]
    if not terminos:
        return mensajes.SIN_INFORMACION
    cuerpo = "\n\n".join(f"• {t.termino}: {t.definicion}" for t in terminos)
    return f"📖 Glosario: {tema}\n\n{cuerpo}\n\n{fuentes([t.cita for t in terminos])}"
