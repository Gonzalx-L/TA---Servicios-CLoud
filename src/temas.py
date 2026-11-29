"""`/temas`: capítulos reales de los libros cargados."""

from pathlib import Path

from src import mensajes
from src.busqueda import RUTA_FRAGMENTOS, cargar_fragmentos


def listar(ruta: Path = RUTA_FRAGMENTOS) -> str:
    """Capítulos por libro; si no hay datos, la lista de ejemplo."""
    if not ruta.exists():
        return mensajes.TEMAS
    libros: dict[str, dict[int, str]] = {}
    for f in cargar_fragmentos(ruta):
        if f.capitulo and f.titulo:
            libros.setdefault(f.libro, {})[f.capitulo] = f.titulo
    if not libros:
        return mensajes.TEMAS
    bloques = "\n\n".join(
        f"📘 {libro}\n" + "\n".join(f"{n}. {t}" for n, t in sorted(capitulos.items()))
        for libro, capitulos in libros.items()
    )
    return f"📚 Temas por capítulo:\n\n{bloques}\n\nUsa /pregunta, /resumen, /glosario o /quiz."
