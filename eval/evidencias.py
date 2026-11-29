"""Gráficas y tablas de evidencia: vectorización, recuperación (RAG) y ejecuciones de n8n.

Uso: python -m eval.evidencias [copia_de_database.sqlite]   (sin costo)

La base de datos de n8n se obtiene con:
docker compose cp n8n:/home/node/.n8n/database.sqlite .
(copia también database.sqlite-wal y borra las copias después).
"""

import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from eval.graficas import COLORES, REJILLA, TINTA, TINTA_SUAVE, _barras, _guardar, _lienzo
from src.busqueda import MODELO, cargar_buscador
from src.citas import _CANDIDATA
from src.config import RAIZ, cargar_config
from src.servicio import FRAGMENTOS

CARPETA = Path(__file__).parent
GRAFICAS = RAIZ / "informe" / "graficas"
SALIDA = CARPETA / "evidencias.md"
WORKFLOW = "asistenteweb0001"
CORTOS = {
    "Ingeniería de prompts para LLMs": "Prompts",
    "Procesamiento práctico del lenguaje natural": "PLN",
}


def _tabla(columnas: list[str], filas: list[list]) -> list[str]:
    lineas = ["| " + " | ".join(columnas) + " |", "|" + " --- |" * len(columnas)]
    return lineas + ["| " + " | ".join(map(str, f)) + " |" for f in filas]


def vectores_por_fragmento(buscador) -> np.ndarray:
    """Promedio normalizado de las ventanas de cada fragmento (solo para dibujar)."""
    suma = np.zeros((len(buscador.fragmentos), buscador.vectores.shape[1]))
    np.add.at(suma, buscador.duenos, buscador.vectores)
    return suma / np.linalg.norm(suma, axis=1, keepdims=True)


def proyectar(matriz: np.ndarray, otros: np.ndarray):
    """Reduce a 2 dimensiones con PCA; devuelve puntos, consultas y varianza explicada."""
    media = matriz.mean(axis=0)
    _, valores, ejes = np.linalg.svd(matriz - media, full_matrices=False)
    base = ejes[:2].T
    varianza = float((valores[:2] ** 2).sum() / (valores**2).sum())
    return (matriz - media) @ base, (otros - media) @ base, varianza


def grafica_mapa(buscador, casos: list[dict], ruta: Path) -> float:
    """Fragmentos de ambos libros y preguntas de prueba en el espacio vectorial."""
    consultas = buscador.codificar([c["entrada"] for c in casos])
    puntos, marcas, varianza = proyectar(vectores_por_fragmento(buscador), consultas)
    figura, eje = _lienzo("Mapa de la vectorización (PCA a 2 dimensiones)")
    figura.set_size_inches(8, 5.5)
    for i, (libro, corto) in enumerate(CORTOS.items()):
        propios = [j for j, f in enumerate(buscador.fragmentos) if f.libro == libro]
        eje.scatter(
            puntos[propios, 0], puntos[propios, 1], s=16, color=COLORES[i], alpha=0.65,
            linewidths=0, label=f"{corto} ({len(propios)} fragmentos)",
        )  # fmt: skip
    eje.scatter(
        marcas[:, 0], marcas[:, 1], s=130, marker="*", color=TINTA, edgecolors="white",
        label="Preguntas de prueba (número)",
    )  # fmt: skip
    for caso, (x, y) in zip(casos, marcas, strict=True):
        eje.annotate(str(caso["id"]), (x, y), xytext=(5, 4), textcoords="offset points")
    eje.set_xticks([])
    eje.set_yticks([])
    eje.spines["bottom"].set_visible(False)
    eje.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 0), ncols=3, fontsize=9)
    _guardar(figura, ruta)
    return varianza


def grafica_capitulos(buscador, ruta: Path) -> None:
    """Fragmentos indexados por capítulo."""
    cuenta = Counter((f.libro, f.capitulo) for f in buscador.fragmentos)
    figura, ejes = plt.subplots(2, 1, figsize=(8, 5.5), dpi=150, sharey=True)
    for i, (eje, (libro, corto)) in enumerate(zip(ejes, CORTOS.items(), strict=True)):
        capitulos = sorted(c for nombre, c in cuenta if nombre == libro)
        barras = eje.bar(capitulos, [cuenta[libro, c] for c in capitulos], color=COLORES[i])
        eje.bar_label(barras, color=TINTA, fontsize=8)
        eje.set_title(f"Fragmentos por capítulo: {corto}", loc="left", color=TINTA, fontsize=11)
        eje.set_xticks(capitulos)
        eje.tick_params(colors=TINTA_SUAVE, length=0)
        eje.spines[["top", "right", "left"]].set_visible(False)
        eje.spines["bottom"].set_color(REJILLA)
        eje.margins(y=0.18)
    _guardar(figura, ruta)


def recuperacion(buscador, casos: list[dict]) -> list[dict]:
    """Qué recupera el RAG en cada prueba que consulta los libros."""
    filas = []
    for caso in casos:
        if caso["comando"] not in FRAGMENTOS:
            continue
        resultados = buscador.buscar(caso["entrada"], FRAGMENTOS[caso["comando"]])
        origen = Counter(
            f"{CORTOS.get(r.fragmento.libro, r.fragmento.libro)} {r.fragmento.capitulo}"
            for r in resultados
        )
        citas = sorted({c.rsplit("cap. ", 1)[1].rstrip("]") for c in _CANDIDATA.findall(
            caso["mensaje"]) if "cap. " in c})  # fmt: skip
        filas.append(
            {
                "id": caso["id"],
                "recuperados": len(resultados),
                "similitudes": [r.similitud for r in resultados],
                "capitulos": ", ".join(f"{c} (×{n})" for c, n in origen.most_common()),
                "citados": ", ".join(citas) or "ninguno",
            }
        )
    return filas


def grafica_similitud(filas: list[dict], umbral: float, ruta: Path) -> None:
    """Similitud de cada fragmento recuperado, por prueba, frente al umbral."""
    figura, eje = _lienzo("Similitud de los fragmentos recuperados", eje_x="Similitud coseno")
    for posicion, fila in enumerate(filas):
        valores = fila["similitudes"]
        eje.hlines(posicion, min(valores), max(valores), color=REJILLA, linewidth=3)
        eje.scatter(valores, [posicion] * len(valores), s=40, color=COLORES[0],
                    edgecolors="white", zorder=3)  # fmt: skip
    eje.axvline(umbral, color=TINTA_SUAVE, linestyle="--", linewidth=1)
    eje.set_yticks(range(len(filas)), [f"Prueba {f['id']}" for f in filas])
    eje.invert_yaxis()
    eje.xaxis.grid(True, color=REJILLA)
    eje.set_xlabel(f"Similitud coseno (línea: umbral {umbral:.2f})", color=TINTA_SUAVE)
    _guardar(figura, ruta)


def leer_ejecuciones(base: Path) -> list[dict]:
    """Metadatos de las ejecuciones del flujo web, de la más antigua a la más reciente."""
    with sqlite3.connect(base) as conexion:
        filas = conexion.execute(
            "select id, status, mode, startedAt, stoppedAt from execution_entity "
            "where workflowId = ? order by id",
            (WORKFLOW,),
        ).fetchall()
    resultado = []
    for numero, estado, modo, inicio, fin in filas:
        segundos = (datetime.fromisoformat(fin) - datetime.fromisoformat(inicio)).total_seconds()
        resultado.append(
            {"id": numero, "estado": estado, "modo": modo, "inicio": inicio, "segundos": segundos}
        )
    return resultado


def emparejar(ejecuciones: list[dict], pruebas: list[dict], margen: float = 3.0) -> list[tuple]:
    """Une cada prueba con la ejecución siguiente de duración compatible, en orden."""
    parejas, desde = [], 0
    # Se busca el último bloque de ejecuciones consecutivas que coincide con las pruebas.
    for desde in range(len(ejecuciones) - len(pruebas), -1, -1):
        bloque = ejecuciones[desde : desde + len(pruebas)]
        if all(
            abs(e["segundos"] - p["segundos"]) <= margen
            for e, p in zip(bloque, pruebas, strict=True)
        ):
            parejas = list(zip(pruebas, bloque, strict=True))
            break
    return parejas


def seccion_n8n(base: Path, todas: list[dict]) -> list[str]:
    """Tabla y gráfica de las ejecuciones de n8n."""
    ejecuciones = leer_ejecuciones(base)
    exitosas = sum(e["estado"] == "success" for e in ejecuciones)
    flujo = json.loads((RAIZ / "n8n" / "flujo_web.json").read_text(encoding="utf-8"))
    lineas = [
        "",
        "## Evidencia de n8n",
        "",
        f"Flujo «{flujo['name']}» (`{WORKFLOW}`). Datos leídos de la base de datos de n8n.",
        "",
        " → ".join(f"**{n['name']}**" for n in flujo["nodes"]),
        "",
        *_tabla(["Indicador", "Valor"], [
            ["Ejecuciones registradas", len(ejecuciones)],
            ["Ejecuciones exitosas", f"{exitosas}/{len(ejecuciones)}"],
        ]),
    ]  # fmt: skip
    parejas = emparejar(ejecuciones, todas)
    if not parejas:
        return lineas + ["", "No se pudieron emparejar las ejecuciones con las pruebas."]
    visibles = [(p, e) for p, e in parejas if not p.get("audio")]
    datos = {f"Prueba {p['id']} (ejec. {e['id']})": e["segundos"] for p, e in visibles}
    _barras(datos, "Duración de cada ejecución en n8n", "Segundos", "%.1f",
            GRAFICAS / "n8n_ejecuciones.png")  # fmt: skip
    filas = [
        [p["id"], e["id"], e["modo"], e["estado"], e["inicio"][:19], f"{e['segundos']:.1f}",
         p["segundos"]]
        for p, e in visibles
    ]  # fmt: skip
    return lineas + [
        "",
        "Cada prueba se emparejó con su ejecución por orden y duración (diferencia máxima 3 s):",
        "",
        *_tabla(
            ["Prueba", "Ejecución n8n", "Modo", "Estado", "Inicio (UTC)", "Segundos en n8n",
             "Segundos medidos"],
            filas,
        ),
        "",
        "![Ejecuciones en n8n](informe/graficas/n8n_ejecuciones.png)",
    ]  # fmt: skip


def main(base: Path | None) -> None:
    """Genera las gráficas y el fragmento Markdown que incluye PRUEBAS.md."""
    todas = json.loads((CARPETA / "resultados_pruebas.json").read_text(encoding="utf-8"))
    todas = todas["resultados"]
    casos = [c for c in todas if not c.get("audio")]
    con_libros = [c for c in casos if c["comando"] in FRAGMENTOS]
    buscador = cargar_buscador()
    umbral = cargar_config().umbral

    varianza = grafica_mapa(buscador, con_libros, GRAFICAS / "vectores_mapa.png")
    grafica_capitulos(buscador, GRAFICAS / "rag_capitulos.png")
    filas = recuperacion(buscador, casos)
    grafica_similitud(filas, umbral, GRAFICAS / "rag_similitud.png")

    lineas = [
        "## Vectorización",
        "",
        *_tabla(["Elemento", "Valor"], [
            ["Fragmentos de los dos libros", len(buscador.fragmentos)],
            ["Ventanas vectorizadas", len(buscador.duenos)],
            ["Dimensiones de cada vector", buscador.vectores.shape[1]],
            ["Modelo (local)", f"`{MODELO.split('/')[1]}`"],
        ]),
        "",
        "![Mapa de la vectorización](informe/graficas/vectores_mapa.png)",
        "",
        f"El mapa reduce {buscador.vectores.shape[1]} dimensiones a 2 y conserva solo el "
        f"{varianza:.0%} de la variación: sirve para ver agrupaciones, no para medir distancias. "
        "Cada punto es el promedio de las ventanas de un fragmento.",
        "",
        "![Fragmentos por capítulo](informe/graficas/rag_capitulos.png)",
        "",
        "## Recuperación (RAG)",
        "",
        "Pregunta → vector → búsqueda híbrida (vectores y BM25) → fragmentos → Claude → "
        "validación de citas. La recuperación de esta tabla se volvió a calcular con el mismo "
        "índice; las preguntas 8 y 9 no recibieron respuesta.",
        "",
        *_tabla(
            ["Prueba", "Fragmentos", "Similitud máx.", "Capítulos recuperados",
             "Capítulos citados"],
            [[f["id"], f["recuperados"], f"{max(f['similitudes']):.3f}", f["capitulos"],
              f["citados"]] for f in filas],
        ),
        "",
        "![Similitud de los fragmentos](informe/graficas/rag_similitud.png)",
        "",
        "Comparación de métodos de búsqueda sobre las preguntas de evaluación:",
        "",
        "![MRR por método](informe/graficas/mrr_por_metodo.png)",
        "",
        "![Similitud por pregunta y umbral](informe/graficas/relevancia.png)",
    ]  # fmt: skip
    if base:
        lineas += seccion_n8n(base, todas)
    capturas = sorted((RAIZ / "informe" / "capturas").glob("*.png"))
    if capturas:
        lineas += ["", "## Capturas de la interfaz"]
        for ruta in capturas:
            titulo = ruta.stem.split("_", 1)[-1].replace("_", " ").capitalize()
            lineas += ["", f"### {titulo}", "", f"![{titulo}](informe/capturas/{ruta.name})"]
    SALIDA.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"Evidencias: {SALIDA}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
