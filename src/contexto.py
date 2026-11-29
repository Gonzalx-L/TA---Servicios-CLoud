"""Delimitadores y citas comunes a los comandos que usan los libros."""

import html

from src.citas import validar_citas
from src.esquemas import Fragmento


def cita_de(fragmento: Fragmento) -> str:
    """Referencia que identifica un fragmento."""
    origen = f"cap. {fragmento.capitulo}" if fragmento.capitulo else f"p. {fragmento.pagina}"
    return f"[{fragmento.libro}, {origen}]"


def etiqueta(nombre: str, texto: str) -> str:
    """Encierra un dato en una etiqueta; se escapa para que no pueda cerrarla."""
    return f"<{nombre}>{html.escape(texto, quote=False)}</{nombre}>"


def construir_contexto(fragmentos: list[Fragmento]) -> str:
    """Bloque `<contexto>` con cada fragmento y su cita."""
    bloques = "\n".join(
        f'<fragmento cita="{html.escape(cita_de(f))}">\n'
        f"{html.escape(f.texto, quote=False)}\n</fragmento>"
        for f in fragmentos
    )
    return f"<contexto>\n{bloques}\n</contexto>"


def con_cita_valida(elementos: list, fragmentos: list[Fragmento]) -> list:
    """Conserva los elementos cuyo campo `cita` es una sola referencia respaldada."""
    validos = []
    for elemento in elementos:
        resultado = validar_citas(elemento.cita, fragmentos)
        if resultado.validas and resultado.citas_encontradas == [elemento.cita]:
            validos.append(elemento)
    return validos


def fuentes(citas: list[str]) -> str:
    """Lista sin repetidos para el final de un mensaje."""
    return "📚 Fuentes:\n" + "\n".join(f"• {c}" for c in dict.fromkeys(citas))
