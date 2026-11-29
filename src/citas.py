"""Validación de citas con formato `[libro, p. N]` o `[libro, cap. N]` (admite rangos N-M)."""

import re

from src.esquemas import Fragmento, ValidacionCitas

# Cualquier corchete que parezca una cita, aunque esté mal escrita.
_CANDIDATA = re.compile(r"\[[^\[\]]*\b(?:pp?|cap)\.\s*\d[^\[\]]*\]")
_CITA = re.compile(
    r"\[(?P<libro>[^\[\]]+?),\s*(?P<tipo>p|cap)\.\s*(?P<ini>\d+)(?:\s*[-–]\s*(?P<fin>\d+))?\]"
)


def validar_citas(respuesta: str, fragmentos: list[Fragmento]) -> ValidacionCitas:
    """Comprueba que cada cita corresponda a páginas o capítulos realmente recuperados.

    Una respuesta sin citas, o con una cita mal formada, no es válida. En un rango,
    todos sus números deben estar entre los fragmentos.
    """
    disponibles = {
        (f.libro.casefold().strip(), "p" if f.pagina else "cap", f.pagina or f.capitulo)
        for f in fragmentos
    }
    encontradas: list[str] = []
    invalidas: list[str] = []

    for cita in _CANDIDATA.findall(respuesta):
        partes = _CITA.fullmatch(cita)
        if partes and _respaldada(partes, disponibles):
            encontradas.append(cita)
        else:
            invalidas.append(cita)

    advertencias = []
    if not encontradas and not invalidas:
        advertencias.append("La respuesta no incluye citas")

    return ValidacionCitas(
        validas=bool(encontradas) and not invalidas,
        citas_encontradas=encontradas,
        citas_invalidas=invalidas,
        advertencias=advertencias,
    )


def _respaldada(partes: re.Match[str], disponibles: set[tuple[str, str, int]]) -> bool:
    libro = partes["libro"].casefold().strip()
    inicio = int(partes["ini"])
    fin = int(partes["fin"] or inicio)
    # El tope evita recorrer rangos absurdos como p. 1-999999999.
    if fin < inicio or fin - inicio >= len(disponibles):
        return False
    return all((libro, partes["tipo"], n) in disponibles for n in range(inicio, fin + 1))
