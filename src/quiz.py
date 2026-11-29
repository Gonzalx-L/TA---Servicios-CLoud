"""`/quiz`: preguntas de práctica con respuesta y origen en JSON."""

from pydantic import BaseModel

from src import mensajes
from src.contexto import con_cita_valida, construir_contexto, etiqueta
from src.esquemas import Fragmento
from src.llm import Claude


class Item(BaseModel):
    """Pregunta, respuesta y cita."""

    pregunta: str
    respuesta: str
    cita: str


class Quiz(BaseModel):
    """Salida estructurada."""

    preguntas: list[Item]


def responder(tema: str, fragmentos: list[Fragmento], claude: Claude) -> str:
    """Solo muestra las preguntas con cita respaldada."""
    mensaje = f"{construir_contexto(fragmentos)}\n{etiqueta('tema', tema)}"
    items = con_cita_valida(claude.consultar("quiz", mensaje, Quiz).preguntas, fragmentos)[:3]
    if not items:
        return mensajes.SIN_INFORMACION
    cuerpo = "\n\n".join(
        f"{i}. {q.pregunta}\n   → {q.respuesta}\n   📚 {q.cita}" for i, q in enumerate(items, 1)
    )
    return f"❓ Quiz: {tema}\n\n{cuerpo}"
