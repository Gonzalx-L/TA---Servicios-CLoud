"""Prueba la memoria conversacional de extremo a extremo y la compara sin memoria.

Uso: python -m eval.conversacion   (necesita los contenedores en marcha; tiene costo)
"""

from pathlib import Path

import httpx

URL = "http://localhost:7860/api/consulta"
CARPETA = Path(__file__).parent
PRIMERA = "¿Qué es few-shot prompting?"
SEGUIMIENTO = "¿Y cuáles son sus inconvenientes?"
AJENA = "¿Y cómo preparo un pastel de chocolate?"


def preguntar(web: httpx.Client, texto: str, historial: list[dict]) -> dict:
    """Envía una pregunta con la conversación indicada."""
    respuesta = web.post(URL, json={"texto": texto, "historial": historial})
    respuesta.raise_for_status()
    return respuesta.json()


def informe(turnos: list[tuple[str, str, dict]]) -> str:
    """Documento Markdown con cada turno."""
    lineas = [
        "# Memoria conversacional",
        "",
        "El navegador guarda los últimos 3 turnos respondidos con citas y los envía con cada "
        "consulta. Claude reescribe la pregunta de seguimiento para que se entienda sola y después "
        "se busca en los libros como siempre.",
    ]
    for titulo, texto, respuesta in turnos:
        lineas += [
            "",
            f"## {titulo}",
            "",
            f"**Se escribió:** {texto}",
            "",
            f"**Se buscó:** {respuesta.get('consulta') or '—'}",
            "",
            "```text",
            respuesta["mensaje"],
            "```",
        ]
    return "\n".join(lineas) + "\n"


if __name__ == "__main__":
    with httpx.Client(timeout=320) as web:
        primera = preguntar(web, PRIMERA, [])
        historial = [{"pregunta": PRIMERA, "respuesta": primera["mensaje"][:2000]}]
        turnos = [
            ("1. Primera pregunta", PRIMERA, primera),
            ("2. Seguimiento sin memoria", SEGUIMIENTO, preguntar(web, SEGUIMIENTO, [])),
            ("3. Seguimiento con memoria", SEGUIMIENTO, preguntar(web, SEGUIMIENTO, historial)),
            ("4. Cambio a un tema ajeno", AJENA, preguntar(web, AJENA, historial)),
        ]
    texto = informe(turnos)
    (CARPETA / "resultados_conversacion.md").write_text(texto, encoding="utf-8")
    print(texto)
