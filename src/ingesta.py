"""Divide libros PDF o Markdown en fragmentos con libro y página o capítulo.

Uso: python -m src.ingesta
"""

import json
import re
import sys
from pathlib import Path

from pypdf import PdfReader

from src.config import RAIZ
from src.esquemas import Fragmento

# Aproximación para español: 800 tokens ~ 550 palabras; solape de 100 tokens ~ 70 palabras.
PALABRAS_POR_FRAGMENTO = 550
PALABRAS_SOLAPE = 70


def limpiar(texto: str) -> str:
    """Une palabras cortadas con guion al final de línea y normaliza espacios."""
    texto = re.sub(r"(\w)-\n(?=[a-záéíóúüñ])", r"\1", texto)
    return " ".join(texto.split())


def fragmentar(
    texto: str, tamano: int = PALABRAS_POR_FRAGMENTO, solape: int = PALABRAS_SOLAPE
) -> list[str]:
    """Divide un texto en trozos de `tamano` palabras que se solapan."""
    if not 0 <= solape < tamano:
        raise ValueError("El solape debe ser menor que el tamaño del fragmento")
    palabras = texto.split()
    trozos = []
    for inicio in range(0, len(palabras), tamano - solape):
        trozos.append(" ".join(palabras[inicio : inicio + tamano]))
        if inicio + tamano >= len(palabras):
            break
    return trozos


def fragmentos_de_paginas(libro: str, paginas: list[str]) -> list[Fragmento]:
    """Fragmenta página por página para que cada cita apunte a una sola página."""
    return [
        Fragmento(id=f"{libro}:{numero}:{i}", libro=libro, pagina=numero, texto=trozo)
        for numero, pagina in enumerate(paginas, start=1)
        for i, trozo in enumerate(fragmentar(limpiar(pagina)))
    ]


def separar_capitulos(texto: str) -> list[tuple[int, str]]:
    """Separa un Markdown en capítulos que empiezan por `Capítulo N.`, numerados en orden.

    Descarta las listas de referencias (`[n] ...`) para que no ensucien la búsqueda.
    """
    capitulos: list[tuple[int, list[str]]] = []
    for linea in texto.splitlines():
        inicio = re.match(r"(?:#+\s*)?Capítulo (\d+)\.", linea)
        if inicio and int(inicio[1]) == len(capitulos) + 1:
            capitulos.append((int(inicio[1]), []))
        if capitulos and not re.match(r"\s*\[\d+\]\s", linea):
            capitulos[-1][1].append(linea)
    return [(numero, "\n".join(lineas)) for numero, lineas in capitulos]


def titulo_de(capitulo: str) -> str:
    """Texto que sigue a `Capítulo N.` en la primera línea, sin palabras repetidas seguidas."""
    titulo = capitulo.split("\n", 1)[0].split(".", 1)[1]
    return re.sub(r"\b(\w+)( \1\b)+", r"\1", " ".join(titulo.split()))


def fragmentos_de_capitulos(libro: str, texto: str) -> list[Fragmento]:
    """Fragmenta capítulo por capítulo para que cada cita apunte a uno solo."""
    return [
        Fragmento(
            id=f"{libro}:c{numero}:{i}",
            libro=libro,
            capitulo=numero,
            titulo=titulo_de(capitulo),
            texto=trozo,
        )
        for numero, capitulo in separar_capitulos(texto)
        for i, trozo in enumerate(fragmentar(limpiar(capitulo)))
    ]


def leer_libro(ruta: Path, titulo: str) -> list[Fragmento]:
    """Convierte un PDF o Markdown en fragmentos."""
    if ruta.suffix.lower() == ".md":
        nuevos = fragmentos_de_capitulos(titulo, ruta.read_text(encoding="utf-8"))
        if not nuevos:
            raise ValueError(f"{ruta.name} no tiene encabezados 'Capítulo N.'")
        print(f"{ruta.name}: {nuevos[-1].capitulo} capítulos, {len(nuevos)} fragmentos")
        return nuevos
    paginas = [pagina.extract_text() or "" for pagina in PdfReader(ruta).pages]
    vacias = sum(1 for p in paginas if not p.strip())
    nuevos = fragmentos_de_paginas(titulo, paginas)
    if not nuevos:
        raise ValueError(f"{ruta.name} no tiene texto extraíble (¿está escaneado?)")
    print(f"{ruta.name}: {len(paginas)} páginas ({vacias} sin texto), {len(nuevos)} fragmentos")
    return nuevos


def cargar_titulos(carpeta: Path) -> dict[str, str]:
    """Lee `libros.json` (archivo -> título para las citas), si existe."""
    ruta = carpeta / "libros.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def ingerir(carpeta: Path, salida: Path) -> int:
    """Procesa los libros de `carpeta`, escribe un JSONL y devuelve el total de fragmentos.

    Si existe `libros.json`, solo se procesan los archivos que lista; si no, todos los PDF.
    """
    titulos = cargar_titulos(carpeta)
    rutas = [carpeta / n for n in titulos] if titulos else sorted(carpeta.glob("*.pdf"))
    if not rutas:
        raise FileNotFoundError(f"No hay libros en {carpeta}: añade PDF o libros.json")

    fragmentos: list[Fragmento] = []
    for ruta in rutas:
        fragmentos.extend(leer_libro(ruta, titulos.get(ruta.name, ruta.stem)))

    salida.parent.mkdir(parents=True, exist_ok=True)
    with salida.open("w", encoding="utf-8") as archivo:
        archivo.writelines(f.model_dump_json() + "\n" for f in fragmentos)
    return len(fragmentos)


if __name__ == "__main__":
    try:
        total = ingerir(RAIZ / "data" / "libros", RAIZ / "data" / "indice" / "fragmentos.jsonl")
    except (FileNotFoundError, ValueError) as error:
        sys.exit(str(error))
    print(f"Listo: {total} fragmentos")
