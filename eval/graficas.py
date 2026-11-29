"""Genera las gráficas del informe a partir de resultados reales.

Uso: python -m eval.graficas   (sin costo; las de uso necesitan consultas registradas)
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from eval.evaluar import MODOS, cargar_casos
from src.busqueda import cargar_buscador
from src.config import RAIZ, cargar_config

SALIDA = RAIZ / "informe" / "graficas"
# Paleta validada para daltonismo; las barras llevan además su valor escrito.
COLORES = ("#2a78d6", "#eb6834", "#1baf7a")
TINTA, TINTA_SUAVE, REJILLA = "#0b0b0b", "#52514e", "#e5e4e0"
NOMBRES = {"hibrida": "Híbrida", "vectores": "Solo vectores", "bm25": "Solo BM25"}


def _lienzo(titulo: str, eje_x: str = "", eje_y: str = ""):
    figura, eje = plt.subplots(figsize=(8, 4.5), dpi=150)
    eje.set_title(titulo, color=TINTA, loc="left", fontsize=12, pad=12)
    eje.set_xlabel(eje_x, color=TINTA_SUAVE)
    eje.set_ylabel(eje_y, color=TINTA_SUAVE)
    eje.tick_params(colors=TINTA_SUAVE, length=0)
    eje.spines[["top", "right", "left"]].set_visible(False)
    eje.spines["bottom"].set_color(REJILLA)
    eje.set_axisbelow(True)
    return figura, eje


def _guardar(figura, ruta: Path) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    figura.tight_layout()
    figura.savefig(ruta)
    plt.close(figura)
    return ruta


def grafica_mrr(resultados: dict, ruta: Path) -> Path:
    """MRR por método de búsqueda, en preguntas básicas y difíciles."""
    grupos = {"basicas": "Básicas", "dificiles": "Difíciles"}
    figura, eje = _lienzo("Rango recíproco medio (MRR) por método de búsqueda", eje_y="MRR")
    ancho = 0.26
    for i, modo in enumerate(MODOS):
        posiciones = [g + (i - 1) * ancho for g in range(len(grupos))]
        valores = [resultados[g][modo]["mrr"] for g in grupos]
        barras = eje.bar(
            posiciones, valores, ancho, label=NOMBRES[modo], color=COLORES[i],
            edgecolor="white", linewidth=2,
        )  # fmt: skip
        eje.bar_label(barras, fmt="%.2f", color=TINTA, fontsize=9, padding=2)
    etiquetas = [
        f"{nombre} ({resultados[g]['hibrida']['acierto_en_5'].split('/')[1]} preguntas)"
        for g, nombre in grupos.items()
    ]
    eje.set_xticks(range(len(grupos)), etiquetas)
    eje.set_ylim(0, 1)
    eje.yaxis.grid(True, color=REJILLA)
    eje.legend(frameon=False, ncols=3, loc="upper center", labelcolor=TINTA_SUAVE)
    return _guardar(figura, ruta)


def grafica_relevancia(dentro: list, fuera: list, umbral: float, ruta: Path) -> Path:
    """Similitud más alta de cada pregunta, válidas frente a ajenas, con el umbral."""
    figura, eje = _lienzo("Similitud más alta por pregunta", eje_x="Similitud coseno")
    series = (("Sobre los libros", dentro), ("Ajenas", fuera))
    for fila, (nombre, valores) in enumerate(series):
        # Pequeño desplazamiento vertical para que los puntos cercanos no se tapen.
        alturas = [fila + ((i % 5) - 2) * 0.06 for i in range(len(valores))]
        eje.scatter(
            sorted(valores), alturas, s=60, color=COLORES[fila], edgecolors="white",
            linewidths=1.5, label=nombre,
        )  # fmt: skip
    eje.axvline(umbral, color=TINTA_SUAVE, linestyle="--", linewidth=1)
    eje.text(umbral, 1.35, f" umbral {umbral:.2f}", color=TINTA_SUAVE, fontsize=9)
    eje.set_yticks(range(2), [f"{n} ({len(v)})" for n, v in series])
    eje.set_ylim(-0.5, 1.5)
    eje.xaxis.grid(True, color=REJILLA)
    return _guardar(figura, ruta)


def leer_registros(ruta: Path) -> list[dict]:
    """Líneas del registro de uso, o lista vacía."""
    if not ruta.exists():
        return []
    return [json.loads(x) for x in ruta.read_text(encoding="utf-8").splitlines() if x]


def promedios(registros: list[dict], clave: str, valor) -> dict[str, float]:
    """Promedio de `valor(registro)` agrupado por `clave`, ignorando los None."""
    grupos: dict[str, list[float]] = {}
    for r in registros:
        numero = valor(r)
        if numero is not None:
            grupos.setdefault(r[clave], []).append(numero)
    return {k: sum(v) / len(v) for k, v in sorted(grupos.items())}


def _barras(datos: dict, titulo: str, unidad: str, formato: str, ruta: Path) -> Path:
    figura, eje = _lienzo(titulo, eje_x=unidad)
    barras = eje.barh(list(datos), list(datos.values()), height=0.55, color=COLORES[0])
    eje.bar_label(barras, fmt=formato, color=TINTA, fontsize=9, padding=3)
    eje.invert_yaxis()
    eje.margins(x=0.15)
    eje.xaxis.grid(True, color=REJILLA)
    return _guardar(figura, ruta)


def graficas_de_uso(registros: list[dict], carpeta: Path) -> list[Path]:
    """Costo y latencia por comando y costo por día. La caché no cuenta como consulta nueva."""
    nuevos = [r | {"dia": r["timestamp"][:10]} for r in registros if not r["desde_cache"]]
    if not nuevos:
        return []
    creadas = []
    latencia = promedios(nuevos, "comando", lambda r: r["latencia_total_ms"] / 1000)
    creadas.append(
        _barras(latencia, "Latencia media por comando (sin caché)", "Segundos", "%.1f",
                carpeta / "latencia_por_comando.png")
    )  # fmt: skip
    costo = promedios(nuevos, "comando", lambda r: r["costo_usd"])
    if costo:
        creadas.append(
            _barras(costo, "Costo medio por consulta (sin caché)", "USD", "%.4f",
                    carpeta / "costo_por_comando.png")
        )  # fmt: skip
    por_dia: dict[str, float] = {}
    for r in nuevos:
        if r["costo_usd"] is not None:
            por_dia[r["dia"]] = por_dia.get(r["dia"], 0) + r["costo_usd"]
    if por_dia:
        creadas.append(
            _barras(dict(sorted(por_dia.items())), "Costo total por día", "USD", "%.4f",
                    carpeta / "costo_por_dia.png")
        )  # fmt: skip
    return creadas


def similitudes(buscador, casos: list[dict]) -> tuple[list[float], list[float]]:
    """Similitud máxima de las preguntas sobre los libros y de las ajenas."""
    dentro, fuera = [], []
    for caso in casos:
        maxima = max(r.similitud for r in buscador.buscar(caso["pregunta"], 5))
        (dentro if caso["libro"] else fuera).append(maxima)
    return dentro, fuera


if __name__ == "__main__":
    config = cargar_config()
    ruta_resultados = Path(__file__).parent / "resultados.json"
    if not ruta_resultados.exists():
        raise SystemExit("Ejecuta antes: python -m eval.evaluar")
    resultados = json.loads(ruta_resultados.read_text(encoding="utf-8"))
    casos = cargar_casos("preguntas.json") + cargar_casos("preguntas_dificiles.json")
    creadas = [
        grafica_mrr(resultados, SALIDA / "mrr_por_metodo.png"),
        grafica_relevancia(
            *similitudes(cargar_buscador(), casos), config.umbral, SALIDA / "relevancia.png"
        ),
    ]
    de_uso = graficas_de_uso(leer_registros(config.ruta_registro), SALIDA)
    for ruta in creadas + de_uso:
        print(ruta.relative_to(RAIZ))
    if not de_uso:
        print("Sin consultas registradas: no se generan las gráficas de costo y latencia.")
