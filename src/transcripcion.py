"""Transcripción local de audio con Whisper (sin costo ni envío a terceros).

Probar un archivo: python -m src.transcripcion audio.ogg
"""

import io
import os
import sys
from functools import cache

from src.config import RAIZ
from src.llm import NoDisponible

MAXIMO_BYTES = 10 * 1024 * 1024
MAXIMO_SEGUNDOS = 300


@cache
def _modelo():
    from faster_whisper import WhisperModel

    return WhisperModel(
        os.getenv("WHISPER_MODELO") or "base",
        device="cpu",
        compute_type="int8",
        download_root=str(RAIZ / "data" / "modelos"),
    )


def transcribir(audio: bytes, modelo=None) -> str:
    """Texto en español de un audio (webm, ogg, mp3, wav, m4a) de hasta 5 minutos."""
    if not audio or len(audio) > MAXIMO_BYTES:
        raise ValueError("El audio está vacío o supera los 10 MB")
    try:
        modelo = modelo or _modelo()
        segmentos, datos = modelo.transcribe(io.BytesIO(audio), language="es", vad_filter=True)
        if datos.duration > MAXIMO_SEGUNDOS:
            raise ValueError("El audio supera los 5 minutos")
        return " ".join(s.text.strip() for s in segmentos).strip()
    except ValueError:
        raise
    except Exception as error:  # La descarga y el decodificado fallan con tipos muy variados.
        raise NoDisponible(f"Transcripción: {type(error).__name__}") from error


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m src.transcripcion <archivo de audio>")
    with open(sys.argv[1], "rb") as archivo:
        print(transcribir(archivo.read()))
