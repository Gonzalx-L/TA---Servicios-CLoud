"""Lógica de los comandos, común a Telegram y a la web."""

import json
import logging
import time
from functools import cache

import anthropic

from src import glosario, mensajes, quiz, rag, resumen, temas, tono
from src.acceso import ControlAcceso
from src.busqueda import Buscador, cargar_buscador, huella
from src.cache import Cache, clave
from src.citas import validar_citas
from src.config import RAIZ, Config
from src.esquemas import MensajeTelegram
from src.llm import Claude, NoDisponible
from src.registro import registrar

logger = logging.getLogger(__name__)

# Fragmentos que recibe cada comando.
FRAGMENTOS = {"pregunta": 8, "resumen": 8, "glosario": 8, "quiz": 6}

_USO = {
    "pregunta": ("tu consulta", "¿qué es few-shot?"),
    "resumen": ("tema", "delimitadores"),
    "glosario": ("tema", "encadenamiento"),
    "tono": ("texto", "Este tutorial es excelente"),
    "quiz": ("tema", "principios"),
}


@cache
def _buscador() -> tuple[Buscador, str]:
    buscador = cargar_buscador()
    return buscador, huella(buscador.fragmentos)


def _version_prompts() -> str:
    rutas = sorted((RAIZ / "prompts").glob("*.md"))
    return clave(*(r.read_text(encoding="utf-8") for r in rutas))


def ejecutar(comando: str, texto: str, config: Config, usuario: str = "web") -> tuple[str, bool]:
    """Resuelve un comando. Devuelve el mensaje y si debe contar para el límite diario."""
    if config.modo_demo:
        ruta = RAIZ / "data" / "demo" / "respuestas.json"
        ejemplos = json.loads(ruta.read_text(encoding="utf-8"))
        return mensajes.DEMO.format(contenido=ejemplos[comando]), True
    if not config.clave_api:
        raise NoDisponible("Falta ANTHROPIC_API_KEY")

    inicio = time.perf_counter()
    buscador, version_indice = None, ""
    if comando != "tono":
        try:
            buscador, version_indice = _buscador()
        except (OSError, ValueError) as error:
            raise NoDisponible("Índice no disponible") from error

    almacen = Cache(config.ruta_estado.parent / "cache.json")
    llave = clave(
        comando,
        " ".join(texto.split()),
        config.modelo,
        str(config.umbral),
        str(FRAGMENTOS.get(comando)),
        _version_prompts(),
        version_indice,
    )
    claude = Claude(anthropic.Anthropic(api_key=config.clave_api, timeout=90), config.modelo)
    fragmentos, similitudes, latencia_busqueda = [], [], 0
    mensaje = almacen.obtener(llave)
    desde_cache = mensaje is not None
    cuenta = True

    if not desde_cache:
        if comando == "tono":
            mensaje = tono.responder(texto, claude)
        else:
            antes = time.perf_counter()
            resultados = buscador.buscar(texto, k=FRAGMENTOS[comando])
            latencia_busqueda = int((time.perf_counter() - antes) * 1000)
            fragmentos = [r.fragmento for r in resultados]
            similitudes = [r.similitud for r in resultados]
            if max(similitudes, default=-1) < config.umbral:
                mensaje, cuenta = mensajes.FUERA_DE_ALCANCE, False
            elif comando == "resumen":
                mensaje = resumen.responder(texto, fragmentos, claude, config.ruta_notas)
            else:
                modulo = {"pregunta": rag, "glosario": glosario, "quiz": quiz}[comando]
                mensaje = modulo.responder(texto, fragmentos, claude)
        if cuenta:
            almacen.guardar(llave, mensaje)

    citas = validar_citas(mensaje, fragmentos).citas_encontradas if fragmentos else []
    registrar(
        config.ruta_registro,
        usuario,
        comando,
        texto,
        num_fragmentos=len(fragmentos),
        relevancia_maxima=round(max(similitudes), 3) if similitudes else None,
        tokens_prompt=claude.tokens_prompt,
        tokens_respuesta=claude.tokens_respuesta,
        costo_usd=None if claude.costo_usd is None else round(claude.costo_usd, 6),
        latencia_busqueda_ms=latencia_busqueda,
        latencia_api_ms=claude.latencia_ms,
        latencia_total_ms=int((time.perf_counter() - inicio) * 1000),
        citas=citas,
        desde_cache=desde_cache,
    )
    return mensaje, cuenta


def atender(entrada: MensajeTelegram, acceso: ControlAcceso, config: Config) -> str:
    """Aplica las reglas de acceso antes de ejecutar cualquier comando."""
    usuario = entrada.usuario_id
    partes = entrada.texto.strip().split(maxsplit=1)
    orden = partes[0] if partes else ""
    argumento = partes[1].strip() if len(partes) > 1 else ""
    # En grupos Telegram envía /comando@nombre_del_bot.
    comando = orden[1:].split("@")[0].lower() if orden.startswith("/") else ""
    es_texto = entrada.tipo == "texto"

    if es_texto and comando == "start":
        if argumento and acceso.registrar(usuario, argumento):
            return mensajes.ACCESO_OK.format(limite=acceso.limite)
        if acceso.autorizado(usuario):
            return mensajes.AYUDA.format(limite=acceso.limite)
        return mensajes.BIENVENIDA

    if not acceso.autorizado(usuario):
        return mensajes.RESTRINGIDO
    if entrada.tipo == "adjunto":
        return mensajes.ADJUNTO
    if entrada.tipo == "voz":
        return mensajes.NO_DISPONIBLE
    if comando == "temas":
        return temas.listar()
    if comando and comando not in _USO:
        return mensajes.AYUDA.format(limite=acceso.limite)

    if not comando:
        comando, argumento = "pregunta", entrada.texto.strip()
    if not argumento:
        nombre, ejemplo = _USO[comando]
        return mensajes.FORMATO.format(comando=comando, argumento=nombre, ejemplo=ejemplo)

    usadas = acceso.reservar(usuario)
    if usadas is None:
        return mensajes.LIMITE.format(limite=acceso.limite)
    try:
        respuesta, cuenta = ejecutar(comando, argumento, config, usuario)
    except NoDisponible as error:
        logger.warning("No disponible: %s", error)
        acceso.devolver(usuario)
        return mensajes.NO_DISPONIBLE
    if not cuenta:
        acceso.devolver(usuario)
        return respuesta
    return f"{respuesta}\n\n{mensajes.CONSUMO.format(usadas=usadas, limite=acceso.limite)}"
