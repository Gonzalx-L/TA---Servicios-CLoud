"""Genera RAG.md: cómo se vectoriza y cómo funciona la recuperación, con datos del índice.

Uso: python -m eval.explicar_rag   (sin costo; no llama a Claude)
"""

import matplotlib.pyplot as plt
import numpy as np

from eval.evaluar import MODOS, cargar_casos, posicion_correcta
from eval.evidencias import CORTOS, _tabla, vectores_por_fragmento
from eval.graficas import COLORES, NOMBRES, REJILLA, TINTA, TINTA_SUAVE, _guardar, _lienzo
from src.busqueda import (
    CANDIDATOS,
    K_FUSION,
    MODELO,
    PALABRAS_AVANCE,
    PALABRAS_VENTANA,
    cargar_buscador,
    tokenizar,
    ventanas,
)
from src.config import RAIZ, cargar_config
from src.ingesta import PALABRAS_POR_FRAGMENTO, PALABRAS_SOLAPE
from src.servicio import FRAGMENTOS

SALIDA = RAIZ / "RAG.md"
GRAFICAS = RAIZ / "informe" / "graficas"
EJEMPLO = "¿Qué es few-shot prompting?"
MAXIMO_K = 12


def posiciones(puntajes: np.ndarray, solo_positivos: bool = False) -> dict[int, int]:
    """Posición (desde 1) de los mejores candidatos de una lista."""
    orden = [int(i) for i in np.argsort(-puntajes)[:CANDIDATOS]]
    if solo_positivos:
        orden = [i for i in orden if puntajes[i] > 0]
    return {indice: lugar for lugar, indice in enumerate(orden, 1)}


def fusionar(vectores: dict[int, int], palabras: dict[int, int], k: int) -> list[dict]:
    """Aporte de cada lista al puntaje RRF de los `k` mejores fragmentos."""
    filas = []
    for indice in vectores.keys() | palabras.keys():
        aporte = [
            1 / (K_FUSION + lista[indice]) if indice in lista else 0.0
            for lista in (vectores, palabras)
        ]
        filas.append(
            {
                "indice": indice,
                "puesto_vectores": vectores.get(indice),
                "puesto_bm25": palabras.get(indice),
                "aporte_vectores": aporte[0],
                "aporte_bm25": aporte[1],
                "total": sum(aporte),
            }
        )
    return sorted(filas, key=lambda f: (-f["total"], f["indice"]))[:k]


def _nombre(fragmento) -> str:
    return f"{CORTOS.get(fragmento.libro, fragmento.libro)} cap. {fragmento.capitulo}"


def grafica_distribucion(valores: list[int], titulo: str, eje_x: str, nombre: str) -> None:
    """Histograma de una cantidad por fragmento."""
    figura, eje = _lienzo(titulo, eje_x=eje_x, eje_y="Fragmentos")
    eje.hist(valores, bins=20, color=COLORES[0], edgecolor="white", linewidth=1.5)
    eje.yaxis.grid(True, color=REJILLA)
    _guardar(figura, GRAFICAS / nombre)


def grafica_vector(vector: np.ndarray, nombre: str) -> None:
    """Primeras 48 componentes de un vector."""
    figura, eje = _lienzo(
        "Primeras 48 de las 384 componentes de un vector", eje_x="Componente", eje_y="Valor"
    )
    parte = vector[:48]
    colores = [COLORES[0] if v >= 0 else COLORES[1] for v in parte]
    eje.bar(range(1, len(parte) + 1), parte, color=colores)
    eje.axhline(0, color=TINTA_SUAVE, linewidth=0.8)
    _guardar(figura, GRAFICAS / nombre)


def mapa_calor(matriz, filas, columnas, titulo: str, nombre: str, alto: float) -> None:
    """Mapa de calor de un solo tono: más oscuro significa más parecido."""
    figura, eje = plt.subplots(figsize=(9, alto), dpi=150)
    imagen = eje.imshow(matriz, cmap="Blues", aspect="auto")
    eje.set_xticks(range(len(columnas)), columnas, rotation=90, fontsize=8)
    eje.set_yticks(range(len(filas)), filas, fontsize=8)
    eje.set_title(titulo, loc="left", color=TINTA, fontsize=12, pad=10)
    eje.tick_params(colors=TINTA_SUAVE, length=0)
    eje.spines[:].set_visible(False)
    figura.colorbar(imagen, ax=eje, shrink=0.8, label="Similitud coseno")
    _guardar(figura, GRAFICAS / nombre)


def grafica_ventanas(valores: np.ndarray, nombre: str) -> None:
    """Similitud de cada ventana de un fragmento con la pregunta."""
    figura, eje = _lienzo(
        "Cada ventana del mejor fragmento frente a la pregunta",
        eje_x="Ventana",
        eje_y="Similitud coseno",
    )
    mejor = int(np.argmax(valores))
    colores = [COLORES[1] if i == mejor else COLORES[0] for i in range(len(valores))]
    barras = eje.bar(range(1, len(valores) + 1), valores, color=colores)
    eje.bar_label(barras, fmt="%.2f", color=TINTA, fontsize=8)
    eje.yaxis.grid(True, color=REJILLA)
    _guardar(figura, GRAFICAS / nombre)


def grafica_fusion(filas: list[dict], etiquetas: list[str], nombre: str) -> None:
    """Barras apiladas con el aporte de vectores y de BM25."""
    figura, eje = _lienzo("Fusión por posición (RRF): aporte de cada búsqueda", "Puntaje RRF")
    izquierda = np.zeros(len(filas))
    for color, clave, rotulo in zip(
        COLORES, ("aporte_vectores", "aporte_bm25"), ("Vectores", "BM25"), strict=False
    ):
        valores = np.array([f[clave] for f in filas])
        eje.barh(
            etiquetas, valores, left=izquierda, color=color, label=rotulo,
            edgecolor="white", linewidth=2,
        )  # fmt: skip
        izquierda += valores
    eje.invert_yaxis()
    eje.legend(frameon=False, loc="lower right")
    eje.xaxis.grid(True, color=REJILLA)
    _guardar(figura, GRAFICAS / nombre)


def aciertos_por_k(buscador, casos: list[dict]) -> dict[str, list[int]]:
    """Preguntas cuyo capítulo esperado aparece entre los k primeros, por método."""
    resultado = {}
    for modo in MODOS:
        lugares = [
            posicion_correcta(c, buscador.buscar(c["pregunta"], MAXIMO_K, modo)) for c in casos
        ]
        resultado[modo] = [
            sum(p is not None and p <= k for p in lugares) for k in range(1, MAXIMO_K + 1)
        ]
    return resultado


def grafica_k(aciertos: dict[str, list[int]], total: int, nombre: str) -> None:
    """Líneas de acierto según el número de fragmentos recuperados."""
    figura, eje = _lienzo(
        f"Acierto según los fragmentos recuperados ({total} preguntas)",
        eje_x="Fragmentos recuperados (k)",
        eje_y="Preguntas acertadas",
    )
    marcas = ("o", "s", "^")
    for (modo, valores), color, marca in zip(aciertos.items(), COLORES, marcas, strict=True):
        eje.plot(
            range(1, MAXIMO_K + 1), valores, color=color, marker=marca, linewidth=2,
            markersize=6, label=NOMBRES[modo],
        )  # fmt: skip
    eje.set_xticks(range(1, MAXIMO_K + 1))
    eje.set_ylim(top=total + 0.5)
    eje.yaxis.grid(True, color=REJILLA)
    eje.legend(frameon=False, loc="lower right")
    _guardar(figura, GRAFICAS / nombre)


def _imagen(titulo: str, nombre: str) -> str:
    return f"![{titulo}](informe/graficas/{nombre})"


def generar() -> None:
    """Calcula los datos, dibuja las gráficas y escribe RAG.md."""
    buscador = cargar_buscador()
    config = cargar_config()
    fragmentos = buscador.fragmentos
    palabras = [len(f.texto.split()) for f in fragmentos]
    por_fragmento = [len(ventanas(f.texto)) for f in fragmentos]
    grafica_distribucion(palabras, "Tamaño de los fragmentos", "Palabras", "rag_tamano.png")
    grafica_distribucion(
        por_fragmento, "Ventanas por fragmento", "Ventanas", "rag_ventanas_por_fragmento.png"
    )

    vector = buscador.codificar([EJEMPLO])[0]
    grafica_vector(vector, "rag_vector.png")

    promedios = vectores_por_fragmento(buscador)
    capitulos = list(dict.fromkeys((f.libro, f.capitulo) for f in fragmentos))
    centros = np.array(
        [
            promedios[[(f.libro, f.capitulo) == c for f in fragmentos]].mean(axis=0)
            for c in capitulos
        ]
    )
    centros /= np.linalg.norm(centros, axis=1, keepdims=True)
    rotulos = [f"{CORTOS.get(libro, libro)} {n}" for libro, n in capitulos]
    mapa_calor(
        centros @ centros.T, rotulos, rotulos, "Parecido entre capítulos",
        "rag_calor_capitulos.png", 7.5,
    )  # fmt: skip

    casos = [
        c for n in ("preguntas.json", "preguntas_dificiles.json") for c in cargar_casos(n)
        if c["libro"]
    ]  # fmt: skip
    muestra = cargar_casos("preguntas.json")[:12]
    matriz = []
    for caso in muestra:
        puntajes = buscador.vectores @ buscador.codificar([caso["pregunta"]])[0]
        matriz.append(
            [
                max(
                    puntajes[j]
                    for j, dueno in enumerate(buscador.duenos)
                    if (fragmentos[dueno].libro, fragmentos[dueno].capitulo) == capitulo
                )
                for capitulo in capitulos
            ]
        )
    mapa_calor(
        np.array(matriz), [f"P{i}" for i in range(1, len(muestra) + 1)], rotulos,
        "Parecido entre preguntas y capítulos", "rag_calor_preguntas.png", 5.5,
    )  # fmt: skip

    # Ejemplo paso a paso con una pregunta.
    puntajes = buscador.vectores @ vector
    similitud = np.full(len(fragmentos), -1.0)
    np.maximum.at(similitud, buscador.duenos, puntajes)
    k = FRAGMENTOS["pregunta"]
    filas = fusionar(
        posiciones(similitud),
        posiciones(buscador.bm25.get_scores(tokenizar(EJEMPLO)), solo_positivos=True),
        k,
    )
    etiquetas = [f"{i}. {_nombre(fragmentos[f['indice']])}" for i, f in enumerate(filas, 1)]
    grafica_fusion(filas, etiquetas, "rag_fusion.png")
    mejor = filas[0]["indice"]
    grafica_ventanas(puntajes[buscador.duenos == mejor], "rag_ventanas.png")

    aciertos = aciertos_por_k(buscador, casos)
    grafica_k(aciertos, len(casos), "rag_acierto_k.png")

    dimensiones = buscador.vectores.shape[1]
    tabla_fusion = _tabla(
        ["Puesto", "Origen", "Similitud", "Puesto vectores", "Puesto BM25", "Puntaje RRF"],
        [
            [
                i,
                _nombre(fragmentos[f["indice"]]),
                f"{similitud[f['indice']]:.3f}",
                f["puesto_vectores"] or "—",
                f["puesto_bm25"] or "—",
                f"{f['total']:.4f}",
            ]
            for i, f in enumerate(filas, 1)
        ],
    )
    lineas = [
        "# Vectorización y RAG",
        "",
        "Cómo el asistente encuentra en los libros la información que luego usa Claude. Todos los "
        "números y gráficas salen del índice del proyecto (`python -m eval.explicar_rag`).",
        "",
        "## El recorrido completo",
        "",
        "```mermaid",
        "flowchart TD",
        "  subgraph Preparacion[Preparación, una sola vez]",
        "    L[Libros] --> F[Fragmentos] --> V[Ventanas]",
        "    V --> E[Modelo de embeddings] --> I[(Índice)]",
        "  end",
        "  subgraph Consulta[En cada consulta]",
        "    Q[Pregunta] --> QV[Vector de la pregunta] --> S[Similitud coseno]",
        "    Q --> B[BM25 por palabras]",
        "    S --> R[Fusión RRF]",
        "    B --> R",
        "    R --> U{Supera el umbral}",
        "    U -- no --> X[Fuera de alcance]",
        "    U -- sí --> C[Claude con los fragmentos] --> VC[Validación de citas] --> A[Respuesta]",
        "  end",
        "  I --> S",
        "  I --> B",
        "```",
        "",
        "## 1. Fragmentar los libros",
        "",
        f"Cada capítulo se divide en fragmentos de hasta {PALABRAS_POR_FRAGMENTO} palabras con "
        f"un solape de {PALABRAS_SOLAPE}, sin cruzar capítulos, para que cada cita apunte a uno "
        "solo.",
        "",
        *_tabla(
            ["Elemento", "Valor"],
            [
                ["Fragmentos", len(fragmentos)],
                [
                    "Palabras por fragmento (mínimo / media / máximo)",
                    f"{min(palabras)} / {np.mean(palabras):.0f} / {max(palabras)}",
                ],
                ["Capítulos", len(capitulos)],
            ],
        ),
        "",
        _imagen("Tamaño de los fragmentos", "rag_tamano.png"),
        "",
        _imagen("Fragmentos por capítulo", "rag_capitulos.png"),
        "",
        "## 2. Dividir en ventanas",
        "",
        f"El modelo de embeddings solo lee 128 tokens. Por eso cada fragmento se parte en "
        f"ventanas de {PALABRAS_VENTANA} palabras que avanzan de {PALABRAS_AVANCE} en "
        f"{PALABRAS_AVANCE}: en total, **{len(buscador.duenos)} ventanas**.",
        "",
        _imagen("Ventanas por fragmento", "rag_ventanas_por_fragmento.png"),
        "",
        "## 3. Convertir texto en vectores",
        "",
        f"El modelo local `{MODELO.split('/')[1]}` convierte cada ventana en un vector de "
        f"**{dimensiones} números** con longitud 1. Textos de significado parecido quedan cerca. "
        "El índice guarda una matriz de "
        f"{buscador.vectores.shape[0]} × {dimensiones}.",
        "",
        f"Ejemplo, la pregunta «{EJEMPLO}»:",
        "",
        _imagen("Componentes de un vector", "rag_vector.png"),
        "",
        "Cada componente por separado no tiene un significado legible; importa el conjunto.",
        "",
        "## 4. Mapas de parecido",
        "",
        _imagen("Mapa de la vectorización", "vectores_mapa.png"),
        "",
        "El mapa anterior reduce los vectores a 2 dimensiones y pierde la mayor parte de la "
        "información; los mapas de calor usan los vectores completos.",
        "",
        _imagen("Parecido entre capítulos", "rag_calor_capitulos.png"),
        "",
        "La escala de este mapa no empieza en cero: todos los capítulos se parecen bastante y el "
        "color solo resalta las diferencias entre ellos. La diagonal es cada capítulo consigo "
        "mismo.",
        "",
        _imagen("Parecido entre preguntas y capítulos", "rag_calor_preguntas.png"),
        "",
        *_tabla(
            ["Código", "Pregunta", "Capítulo esperado"],
            [
                [
                    f"P{i}",
                    c["pregunta"],
                    f"{CORTOS.get(c['libro'], c['libro'])} {', '.join(map(str, c['capitulos']))}",
                ]
                for i, c in enumerate(muestra, 1)
            ],
        ),
        "",
        "## 5. Buscar: similitud coseno",
        "",
        "La similitud coseno es el producto de dos vectores de longitud 1. Un fragmento toma el "
        "valor de su **mejor ventana**.",
        "",
        _imagen("Similitud por ventana", "rag_ventanas.png"),
        "",
        "## 6. Combinar con BM25 (búsqueda híbrida)",
        "",
        "BM25 puntúa las palabras que coinciden, dando más peso a las poco comunes. Las dos "
        f"listas se unen con *Reciprocal Rank Fusion*: cada una aporta 1 / ({K_FUSION} + "
        f"puesto), considerando los {CANDIDATOS} primeros. Para «{EJEMPLO}» se eligen {k} "
        "fragmentos:",
        "",
        *tabla_fusion,
        "",
        _imagen("Fusión RRF", "rag_fusion.png"),
        "",
        "Un fragmento que aparece en las dos listas sube, aunque otro tenga mayor similitud pero "
        "solo aparezca en una.",
        "",
        "## 7. Cuántos fragmentos recuperar",
        "",
        _imagen("Acierto según k", "rag_acierto_k.png"),
        "",
        *_tabla(
            ["Método", "k = 1", "k = 5", "k = 8", f"k = {MAXIMO_K}"],
            [
                [NOMBRES[m]] + [f"{v[i - 1]}/{len(casos)}" for i in (1, 5, 8, MAXIMO_K)]
                for m, v in aciertos.items()
            ],
        ),
        "",
        "Primer k con el que cada método alcanza su mejor resultado: "
        + "; ".join(
            f"{NOMBRES[m]}, k = {v.index(max(v)) + 1} ({max(v)}/{len(casos)})"
            for m, v in aciertos.items()
        )
        + ". En este conjunto la búsqueda híbrida no supera a la de solo vectores.",
        "",
        f"`/pregunta` usa k = {k}; resumen y glosario, {FRAGMENTOS['resumen']}; quiz, "
        f"{FRAGMENTOS['quiz']}. Las preguntas y sus capítulos esperados los preparó el equipo "
        "del proyecto; son pocas y no permiten generalizar.",
        "",
        "## 8. Decidir si se responde",
        "",
        f"Si ningún fragmento llega a **{config.umbral:.2f}** de similitud, se responde «fuera "
        "de alcance» sin llamar a Claude.",
        "",
        _imagen("Similitud por pregunta y umbral", "relevancia.png"),
        "",
        "El umbral no basta: algunas preguntas ajenas lo superan y las rechaza Claude, que solo "
        "puede usar los fragmentos recibidos. Después, el código comprueba que cada cita "
        "corresponda a un capítulo recuperado.",
    ]
    SALIDA.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"Documento: {SALIDA}")


if __name__ == "__main__":
    generar()
