"""Pruebas de extremo a extremo (web → n8n → servicio → Claude) e informe PRUEBAS.md.

Uso: python -m eval.pruebas             (ejecuta los casos; tiene costo)
     python -m eval.pruebas --informe   (regenera el informe sin llamar a nada)

Necesita los contenedores en marcha, MODO_DEMO=false y la clave en .env.
"""

import base64
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

from eval.graficas import _barras, leer_registros
from src.config import RAIZ

CARPETA = Path(__file__).parent
RESULTADOS = CARPETA / "resultados_pruebas.json"
INFORME = RAIZ / "PRUEBAS.md"
GRAFICAS = RAIZ / "informe" / "graficas"
REGISTRO = RAIZ / "logs" / "metricas.jsonl"
URL = "http://localhost:7860/api/consulta"


def cumple(caso: dict, mensaje: str, transcripcion: str) -> bool:
    """El resultado contiene todo lo esperado (sin distinguir mayúsculas)."""
    texto = mensaje.casefold()
    ok = all(parte.casefold() in texto for parte in caso["contiene"])
    esperada = caso.get("transcripcion_contiene", "")
    return ok and esperada.casefold() in transcripcion.casefold()


def metricas(nuevos: list[dict]) -> dict:
    """Suma los registros que dejó una prueba."""
    costos = [r["costo_usd"] for r in nuevos]
    return {
        "tokens_entrada": sum(r["tokens_prompt"] for r in nuevos),
        "tokens_salida": sum(r["tokens_respuesta"] for r in nuevos),
        "costo_usd": None if None in costos else round(sum(costos), 6),
        "relevancia": next(
            (r["relevancia_maxima"] for r in nuevos if r["relevancia_maxima"] is not None), None
        ),
        "desde_cache": any(r["desde_cache"] for r in nuevos),
    }


def ejecutar_caso(cliente: httpx.Client, caso: dict) -> dict:
    """Envía un caso a la interfaz y recoge respuesta, tiempo y consumo."""
    datos = {"comando": caso["comando"]}
    if caso.get("audio"):
        audio = (CARPETA / caso["entrada"]).read_bytes()
        datos["audio_base64"] = base64.b64encode(audio).decode()
    else:
        datos["texto"] = caso["entrada"]
    antes = len(leer_registros(REGISTRO))
    inicio = time.perf_counter()
    respuesta = cliente.post(URL, json=datos)
    segundos = time.perf_counter() - inicio
    respuesta.raise_for_status()
    cuerpo = respuesta.json()
    mensaje, transcripcion = cuerpo["mensaje"], cuerpo.get("transcripcion", "")
    return {
        **caso,
        "mensaje": mensaje,
        "transcripcion": transcripcion,
        "cumple": cumple(caso, mensaje, transcripcion),
        "segundos": round(segundos, 1),
        **metricas(leer_registros(REGISTRO)[antes:]),
    }


def _celda(texto: str, largo: int = 90) -> str:
    plano = " ".join(texto.split()).replace("|", "/")
    return plano if len(plano) <= largo else plano[: largo - 1] + "…"


def _estado(fila: dict | None) -> str:
    if fila is None:
        return "no existía"
    if fila["cumple"]:
        return "Sí"
    mensaje = fila["mensaje"].casefold()
    rechazo = "tema no encontrado" in mensaje or "fuera de alcance" in mensaje
    return "No (rechazó sin responder)" if rechazo else "No"


def comparacion(antes: list[dict], ahora: list[dict]) -> list[str]:
    """Tabla de la primera ronda frente a la actual, sin ocultar los fallos."""
    previas = {f["id"]: f for f in antes}
    lineas = [
        "",
        "## Comparación entre rondas",
        "",
        "| N.º | Prueba | Ronda 1 | Ronda 2 |",
        "| --- | --- | --- | --- |",
    ]
    for f in ahora:
        lineas.append(
            f"| {f['id']} | {f['nombre']} | {_estado(previas.get(f['id']))} | {_estado(f)} |"
        )
    totales = [f"**{sum(f['cumple'] for f in grupo)}/{len(grupo)}**" for grupo in (antes, ahora)]
    return lineas + [f"| **Total** |  | {totales[0]} | {totales[1]} |"]


def informe(datos: dict) -> str:
    """Documento Markdown con tablas, gráficas y respuestas completas."""
    filas = [f for f in datos["resultados"] if not f.get("audio")]
    con_audio = [f for f in datos["resultados"] if f.get("audio")]
    nota = []
    if con_audio:
        superadas = sum(f["cumple"] for f in con_audio)
        nota = [
            "",
            f"**Alcance:** este informe cubre las consultas de texto. Se ejecutaron además "
            f"{len(con_audio)} pruebas con audio ({superadas} superadas), que no se incluyen en "
            "estas cifras ni tablas.",
        ]
    aprobadas = sum(f["cumple"] for f in filas)
    costo = sum(f["costo_usd"] or 0 for f in filas)
    media = sum(f["segundos"] for f in filas) / len(filas)
    lineas = [
        "# Pruebas del asistente",
        "",
        f"Ejecutadas el {datos['fecha']} contra la API real de Claude, por el recorrido "
        "interfaz web → n8n → servicio Python.",
        *nota,
        "",
        "## Resumen",
        "",
        "| Indicador | Valor |",
        "| --- | --- |",
        f"| Pruebas que cumplen lo esperado | {aprobadas}/{len(filas)} |",
        f"| Costo total | {costo:.4f} USD |",
        f"| Tiempo medio por prueba | {media:.1f} s |",
        f"| Tokens de entrada | {sum(f['tokens_entrada'] for f in filas)} |",
        f"| Tokens de salida | {sum(f['tokens_salida'] for f in filas)} |",
        "",
        "## Resultados",
        "",
        "| N.º | Prueba | Entrada | Resultado esperado | Cumple |",
        "| --- | --- | --- | --- | --- |",
    ]
    for f in filas:
        marca = "Sí" if f["cumple"] else "**No**"
        lineas.append(
            f"| {f['id']} | {f['nombre']} | {_celda(f['entrada'])} | {f['esperado']} | {marca} |"
        )
    if datos.get("ronda_anterior"):
        previas = [f for f in datos["ronda_anterior"] if not f.get("audio")]
        lineas += comparacion(previas, filas)
    if datos.get("analisis"):
        lineas += ["", "## Análisis", "", *datos["analisis"]]
    lineas += [
        "",
        "## Consumo y tiempos",
        "",
        "| N.º | Comando | Segundos | Tokens entrada | Tokens salida | Costo USD | Similitud |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for f in filas:
        precio = "sin dato" if f["costo_usd"] is None else f"{f['costo_usd']:.4f}"
        parecido = "—" if f["relevancia"] is None else f"{f['relevancia']:.3f}"
        cache = " (caché)" if f["desde_cache"] else ""
        lineas.append(
            f"| {f['id']} | {f['comando']}{cache} | {f['segundos']} | {f['tokens_entrada']} | "
            f"{f['tokens_salida']} | {precio} | {parecido} |"
        )
    lineas += [
        "",
        "## Gráficas",
        "",
        "![Tiempo por prueba](informe/graficas/pruebas_tiempo.png)",
        "",
        "![Costo por prueba](informe/graficas/pruebas_costo.png)",
        "",
        "Promedios de todas las consultas registradas, no solo de estas pruebas:",
        "",
        "![Latencia por comando](informe/graficas/latencia_por_comando.png)",
        "",
        "![Costo por comando](informe/graficas/costo_por_comando.png)",
        "",
        *datos.get("evidencias", []),
        *datos.get("anexos", []),
        "",
        "## Cómo se comprueba",
        "",
        "«Cumple» es una comprobación automática: la respuesta contiene el texto, la clase o la "
        "cita esperada, definidos en `eval/casos_pruebas.json` antes de ejecutar. No demuestra "
        "por sí sola que el contenido sea correcto; para eso hay que leer las respuestas.",
        "",
        "## Respuestas completas",
    ]
    for f in filas:
        lineas += ["", f"### {f['id']}. {f['nombre']}", "", f"**Entrada:** {f['entrada']}"]
        if f["transcripcion"]:
            lineas += ["", f"**Transcripción:** {f['transcripcion']}"]
        lineas += ["", "```text", f["mensaje"].replace("```", "'''"), "```"]
    return "\n".join(lineas) + "\n"


ANEXOS = (
    "notas_temario.md",
    "resultados_conversacion.md",
    "resultados_audio.md",
    "resultados_shots.md",
    "resultados_shots_dificiles.md",
)
TITULOS = {
    "resultados_shots.md": "# Comparación de ejemplos: conjunto fácil",
    "resultados_shots_dificiles.md": "# Comparación de ejemplos: conjunto difícil",
}


def bajar_titulos(texto: str) -> list[str]:
    """Baja un nivel los títulos Markdown, sin tocar los bloques de código."""
    lineas, en_codigo = [], False
    for linea in texto.splitlines():
        if linea.startswith("```"):
            en_codigo = not en_codigo
        lineas.append(f"#{linea}" if linea.startswith("#") and not en_codigo else linea)
    return lineas


def anexos(carpeta: Path) -> list[str]:
    """Une los resultados de las demás evaluaciones que ya se hayan ejecutado."""
    lineas = []
    for nombre in ANEXOS:
        ruta = carpeta / nombre
        if not ruta.exists():
            continue
        texto = ruta.read_text(encoding="utf-8")
        if nombre in TITULOS:
            # Las tablas de comparación no traen título propio y usan `##` por variante.
            texto = f"{TITULOS[nombre]}\n\n{texto}"
        lineas += ["", *bajar_titulos(texto)]
    return lineas


def graficar(filas: list[dict]) -> None:
    """Barras de tiempo y costo por prueba."""
    etiquetas = [f"{f['id']}. {f['nombre']}" for f in filas]
    tiempos = dict(zip(etiquetas, (f["segundos"] for f in filas), strict=True))
    costos = dict(zip(etiquetas, (f["costo_usd"] or 0 for f in filas), strict=True))
    _barras(tiempos, "Tiempo por prueba", "Segundos", "%.1f", GRAFICAS / "pruebas_tiempo.png")
    _barras(costos, "Costo por prueba", "USD", "%.4f", GRAFICAS / "pruebas_costo.png")


if __name__ == "__main__":
    if "--informe" not in sys.argv:
        casos = json.loads((CARPETA / "casos_pruebas.json").read_text(encoding="utf-8"))
        resultados = []
        with httpx.Client(timeout=320) as web:
            for caso in casos:
                resultados.append(ejecutar_caso(web, caso))
                ultimo = resultados[-1]
                print(f"{caso['id']:>2} cumple={ultimo['cumple']} {ultimo['segundos']} s")
        datos = {"fecha": datetime.now().strftime("%d/%m/%Y %H:%M"), "resultados": resultados}
        anterior = CARPETA / "resultados_pruebas_ronda1.json"
        if anterior.exists():
            previo = json.loads(anterior.read_text(encoding="utf-8"))
            datos["ronda_anterior"] = previo["resultados"]
        RESULTADOS.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    datos = json.loads(RESULTADOS.read_text(encoding="utf-8"))
    graficar([f for f in datos["resultados"] if not f.get("audio")])
    evidencias = CARPETA / "evidencias.md"
    if evidencias.exists():
        datos["evidencias"] = ["", *evidencias.read_text(encoding="utf-8").splitlines()]
    datos["anexos"] = anexos(CARPETA)
    INFORME.write_text(informe(datos), encoding="utf-8")
    print(f"Informe: {INFORME}")
