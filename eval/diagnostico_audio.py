"""Mide la transcripción de Whisper con frases conocidas y compara dos modelos.

Uso: python -m eval.diagnostico_audio   (local y sin costo; descarga los modelos)
Los audios están en eval/audios/ y su texto correcto en eval/audios/frases.json.
"""

import json
import time
import unicodedata
from pathlib import Path

from src.config import RAIZ

CARPETA = Path(__file__).parent
AUDIOS = CARPETA / "audios"
MODELOS = ("base", "small")


def palabras(texto: str) -> list[str]:
    """Palabras sin mayúsculas, tildes ni puntuación."""
    separado = unicodedata.normalize("NFKD", texto.casefold())
    sin_tildes = "".join(c for c in separado if not unicodedata.combining(c))
    return "".join(c if c.isalnum() else " " for c in sin_tildes).split()


def errores(correcto: list[str], obtenido: list[str]) -> int:
    """Distancia de edición entre dos listas de palabras."""
    fila = list(range(len(obtenido) + 1))
    for i, esperada in enumerate(correcto, 1):
        anterior, fila[0] = fila[0], i
        for j, vista in enumerate(obtenido, 1):
            costo = min(fila[j] + 1, fila[j - 1] + 1, anterior + (esperada != vista))
            anterior, fila[j] = fila[j], costo
    return fila[-1]


def medir(nombre: str, frases: list[dict]) -> dict:
    """Transcribe todas las frases con un modelo."""
    from faster_whisper import WhisperModel

    modelo = WhisperModel(
        nombre, device="cpu", compute_type="int8", download_root=str(RAIZ / "data" / "modelos")
    )
    filas, inicio = [], time.perf_counter()
    for frase in frases:
        segmentos, _ = modelo.transcribe(
            str(AUDIOS / frase["archivo"]), language="es", vad_filter=True
        )
        texto = " ".join(s.text.strip() for s in segmentos)
        correcto = palabras(frase["texto"])
        filas.append(
            {
                "archivo": frase["archivo"],
                "obtenido": texto,
                "errores": errores(correcto, palabras(texto)),
                "palabras": len(correcto),
            }
        )
    return {"segundos": (time.perf_counter() - inicio) / len(frases), "filas": filas}


def informe(frases: list[dict], resultados: dict) -> str:
    """Tablas Markdown con la tasa de error por palabra de cada modelo."""
    lineas = [
        "# Diagnóstico de la transcripción",
        "",
        "Frases leídas por una voz sintética de Windows, con texto correcto conocido. La tasa de "
        "error por palabra ignora mayúsculas, tildes y puntuación.",
        "",
        "| Modelo | Palabras erradas | Tasa de error | Segundos por audio |",
        "| --- | --- | --- | --- |",
    ]
    for nombre, r in resultados.items():
        mal = sum(f["errores"] for f in r["filas"])
        total = sum(f["palabras"] for f in r["filas"])
        lineas.append(f"| {nombre} | {mal}/{total} | {mal / total:.1%} | {r['segundos']:.1f} |")
    for i, frase in enumerate(frases):
        lineas += ["", f"## {frase['archivo']}", "", f"- **Correcto:** {frase['texto']}"]
        for nombre, r in resultados.items():
            fila = r["filas"][i]
            lineas.append(f"- **{nombre}** ({fila['errores']} errores): {fila['obtenido']}")
    return "\n".join(lineas) + "\n"


if __name__ == "__main__":
    casos = json.loads((AUDIOS / "frases.json").read_text(encoding="utf-8"))
    medidas = {nombre: medir(nombre, casos) for nombre in MODELOS}
    texto = informe(casos, medidas)
    (CARPETA / "resultados_audio.md").write_text(texto, encoding="utf-8")
    print(texto)
