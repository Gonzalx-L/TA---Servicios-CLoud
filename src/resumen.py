"""`/resumen`: cadena de tres pasos (extraer, resumir y verificar)."""

import re
from pathlib import Path

from pydantic import BaseModel

from src import mensajes
from src.contexto import con_cita_valida, construir_contexto, etiqueta, fuentes
from src.esquemas import Fragmento
from src.llm import Claude

MAXIMO_PUNTOS = 6


class Punto(BaseModel):
    """Idea y la cita que la respalda."""

    texto: str
    cita: str


class Puntos(BaseModel):
    """Salida de los pasos de extracción y resumen."""

    puntos: list[Punto]


class Verificacion(BaseModel):
    """Números de los puntos respaldados por el contexto."""

    respaldados: list[int]


class Resumen(BaseModel):
    """Resultado final en JSON."""

    tema: str
    puntos_clave: list[Punto]
    citas: list[str]


def crear_resumen(tema: str, fragmentos: list[Fragmento], claude: Claude) -> Resumen | None:
    """Devuelve None si ningún punto supera las comprobaciones."""
    contexto = construir_contexto(fragmentos)
    consulta = etiqueta("tema", tema)

    extraidos = claude.consultar("resumen_extraer", f"{contexto}\n{consulta}", Puntos)
    ideas = con_cita_valida(extraidos.puntos, fragmentos)
    if not ideas:
        return None

    lista = etiqueta("ideas", "\n".join(f"- {p.texto} {p.cita}" for p in ideas))
    resumidos = claude.consultar("resumen_resumir", f"{lista}\n{consulta}", Puntos)
    puntos = con_cita_valida(resumidos.puntos, fragmentos)[:MAXIMO_PUNTOS]
    if not puntos:
        return None

    numerados = "\n".join(f"{i}. {p.texto} {p.cita}" for i, p in enumerate(puntos, 1))
    mensaje = f"{contexto}\n{etiqueta('puntos', numerados)}"
    revision = claude.consultar("resumen_verificar", mensaje, Verificacion)
    finales = [p for i, p in enumerate(puntos, 1) if i in revision.respaldados]
    if not finales:
        return None
    citas = list(dict.fromkeys(p.cita for p in finales))
    return Resumen(tema=tema, puntos_clave=finales, citas=citas)


def formatear(resumen: Resumen) -> str:
    """Texto para el usuario."""
    puntos = "\n\n".join(f"{i}. {p.texto} {p.cita}" for i, p in enumerate(resumen.puntos_clave, 1))
    return f"📄 Resumen: {resumen.tema}\n\n🔑 Puntos clave:\n\n{puntos}\n\n{fuentes(resumen.citas)}"


def guardar(resumen: Resumen, carpeta: Path) -> Path:
    """Guarda el resumen como Markdown (para Obsidian, S3 o PDF)."""
    nombre = re.sub(r"[^\w-]+", "-", resumen.tema.lower()).strip("-")[:60] or "resumen"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{nombre}.md"
    ruta.write_text(formatear(resumen) + "\n", encoding="utf-8")
    return ruta


def responder(tema: str, fragmentos: list[Fragmento], claude: Claude, carpeta: Path) -> str:
    """Ejecuta la cadena, guarda el resultado y devuelve el mensaje."""
    resumen = crear_resumen(tema, fragmentos, claude)
    if resumen is None:
        return mensajes.SIN_INFORMACION
    guardar(resumen, carpeta)
    return formatear(resumen)
