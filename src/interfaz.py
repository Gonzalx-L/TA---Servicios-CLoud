"""Atiende las consultas de la interfaz web (texto o audio) que llegan por n8n."""

import base64
import binascii
import logging

import anthropic
from pydantic import BaseModel

from src import temas
from src.config import Config
from src.contexto import etiqueta
from src.esquemas import ConsultaInterfaz, RespuestaInterfaz
from src.llm import Claude, NoDisponible
from src.memoria import reformular
from src.registro import registrar
from src.servicio import ejecutar
from src.transcripcion import transcribir

logger = logging.getLogger(__name__)

USUARIO_WEB = "web"
NO_DISPONIBLE = (
    "⚠️ Servicio no disponible. Revisa que la clave ANTHROPIC_API_KEY esté en .env, que el "
    "índice exista y que haya conexión."
)


AUDIO_NO_VALIDO = (
    "No pude usar ese audio. Comprueba que sea un archivo de audio de hasta 10 MB y 5 minutos."
)


class ResumenAudio(BaseModel):
    """Salida estructurada."""

    resumen: str


def resumir_audio(transcripcion: str, config: Config) -> str:
    """Resume lo dicho en una nota de voz y registra su costo."""
    if not config.clave_api:
        raise NoDisponible("Falta ANTHROPIC_API_KEY")
    claude = Claude(anthropic.Anthropic(api_key=config.clave_api, timeout=90), config.modelo)
    mensaje = etiqueta("transcripcion", transcripcion)
    resumen = claude.consultar("resumen_audio", mensaje, ResumenAudio).resumen
    registrar(
        config.ruta_registro,
        USUARIO_WEB,
        "voz",
        transcripcion,
        num_fragmentos=0,
        relevancia_maxima=None,
        tokens_prompt=claude.tokens_prompt,
        tokens_respuesta=claude.tokens_respuesta,
        costo_usd=None if claude.costo_usd is None else round(claude.costo_usd, 6),
        latencia_busqueda_ms=0,
        latencia_api_ms=claude.latencia_ms,
        latencia_total_ms=claude.latencia_ms,
        citas=[],
        desde_cache=False,
    )
    return resumen


def atender_interfaz(datos: ConsultaInterfaz, config: Config) -> RespuestaInterfaz:
    """Transcribe el audio si lo hay y ejecuta el comando elegido."""
    if datos.comando == "temas":
        return RespuestaInterfaz(mensaje=temas.listar())

    texto, transcripcion = datos.texto.strip(), ""
    try:
        if datos.audio_base64:
            try:
                audio = base64.b64decode(datos.audio_base64, validate=True)
                transcripcion = transcribir(audio)
            except (binascii.Error, ValueError) as error:
                logger.warning("Audio rechazado: %s", error)
                return RespuestaInterfaz(mensaje=AUDIO_NO_VALIDO)
            if not transcripcion:
                return RespuestaInterfaz(mensaje="No se escuchó ninguna palabra en el audio.")
            texto = transcripcion[:4096]
        if not texto:
            return RespuestaInterfaz(mensaje="Escribe una consulta o graba un audio.")

        consulta = texto
        # El tono analiza el texto tal cual: no usa la conversación.
        if datos.historial and datos.comando != "tono" and not config.modo_demo:
            consulta = reformular(texto, datos.historial, config, USUARIO_WEB)
        mensaje, _ = ejecutar(datos.comando, consulta, config, USUARIO_WEB)
        if consulta != texto:
            mensaje = f"🔎 Entendí: {consulta}\n\n{mensaje}"
        if transcripcion and datos.comando == "pregunta" and not config.modo_demo:
            mensaje = f"🗒️ Resumen del audio: {resumir_audio(texto, config)}\n\n{mensaje}"
    except NoDisponible as error:
        logger.warning("No disponible: %s", error)
        return RespuestaInterfaz(mensaje=NO_DISPONIBLE, transcripcion=transcripcion)
    return RespuestaInterfaz(mensaje=mensaje, transcripcion=transcripcion, consulta=consulta)
