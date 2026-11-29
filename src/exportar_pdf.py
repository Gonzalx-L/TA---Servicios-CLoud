"""Une los resúmenes de `notas/resumenes/` en un PDF.

Uso: python -m src.exportar_pdf
"""

import sys
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

from src.config import RAIZ


def limpiar(linea: str) -> str:
    """Quita lo que la fuente estándar del PDF no puede dibujar (por ejemplo, emojis)."""
    linea = linea.replace("→", "->")
    return linea.encode("cp1252", "ignore").decode("cp1252").strip()


def exportar(carpeta: Path, salida: Path) -> int:
    """Crea el PDF, un resumen por página, y devuelve cuántos incluyó."""
    rutas = sorted(carpeta.glob("*.md"))
    if not rutas:
        raise FileNotFoundError(f"No hay resúmenes en {carpeta}")
    estilos = getSampleStyleSheet()
    contenido = []
    for i, ruta in enumerate(rutas):
        if i:
            contenido.append(PageBreak())
        lineas = [limpiar(x) for x in ruta.read_text(encoding="utf-8").splitlines()]
        lineas = [x for x in lineas if x]
        contenido.append(Paragraph(escape(lineas[0] if lineas else ruta.stem), estilos["Title"]))
        for linea in lineas[1:]:
            contenido += [Paragraph(escape(linea), estilos["BodyText"]), Spacer(1, 6)]
    salida.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(salida), pagesize=A4, title="Resúmenes").build(contenido)
    return len(rutas)


if __name__ == "__main__":
    destino = RAIZ / "informe" / "resumenes.pdf"
    try:
        total = exportar(RAIZ / "notas" / "resumenes", destino)
    except FileNotFoundError as error:
        sys.exit(str(error))
    print(f"{destino}: {total} resúmenes")
