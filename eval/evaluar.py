"""Evaluación de la recuperación y, con --api, de las respuestas.

Uso: python -m eval.evaluar                      (sin costo)
     python -m eval.evaluar --api                (llama a Claude; tiene costo)
     python -m eval.evaluar --api --bocadillo    (variante del prompt, para comparar)
"""

import json
import sys
from pathlib import Path
from typing import Literal

import anthropic
from pydantic import BaseModel

from src import mensajes, rag
from src.busqueda import cargar_buscador
from src.config import cargar_config
from src.contexto import construir_contexto, etiqueta
from src.llm import Claude
from src.servicio import FRAGMENTOS

CARPETA = Path(__file__).parent
K = 5
MODOS = ("hibrida", "vectores", "bm25")
ASPECTOS = ("respaldo", "citas", "pertinencia")
Nota = Literal[1, 2, 3, 4, 5]


class Juicio(BaseModel):
    """Evaluación SOMA: preguntas concretas, escala ordinal y varios aspectos."""

    analisis: str
    respaldo: Nota
    citas: Nota
    pertinencia: Nota


def posicion_correcta(caso: dict, resultados: list) -> int | None:
    """Posición (desde 1) del primer fragmento de un capítulo esperado, o None."""
    for posicion, r in enumerate(resultados, 1):
        f = r.fragmento
        if f.libro == caso["libro"] and f.capitulo in caso["capitulos"]:
            return posicion
    return None


def evaluar_recuperacion(buscador, casos: list[dict], umbral: float) -> dict:
    """Acierto en 1 y en K, y rango recíproco medio (MRR) por modo; filtro por umbral."""
    dentro = [c for c in casos if c["libro"]]
    fuera = [c for c in casos if not c["libro"]]
    metricas = {}
    for modo in MODOS:
        posiciones = [posicion_correcta(c, buscador.buscar(c["pregunta"], K, modo)) for c in dentro]
        metricas[modo] = {
            "acierto_en_1": f"{sum(p == 1 for p in posiciones)}/{len(dentro)}",
            f"acierto_en_{K}": f"{sum(p is not None for p in posiciones)}/{len(dentro)}",
            "mrr": round(sum(1 / p for p in posiciones if p) / max(len(dentro), 1), 3),
        }

    def supera(caso):
        return max(r.similitud for r in buscador.buscar(caso["pregunta"], K)) >= umbral

    bloqueadas = sum(not supera(c) for c in dentro)
    rechazadas = sum(not supera(c) for c in fuera)
    metricas["validas_bloqueadas_por_umbral"] = f"{bloqueadas}/{len(dentro)}"
    metricas["ajenas_rechazadas_por_umbral"] = f"{rechazadas}/{len(fuera)}"
    return metricas


def evaluar_respuestas(buscador, casos: list[dict], config, bocadillo: bool):
    """Respuestas completas: rechazo de ajenas y puntuación SOMA juzgada por Claude."""
    cliente = anthropic.Anthropic(api_key=config.clave_api, timeout=90)
    claude = Claude(cliente, config.modelo)
    detalle = []
    for caso in casos:
        # El mismo número de fragmentos que usa el comando /pregunta.
        resultados = buscador.buscar(caso["pregunta"], FRAGMENTOS["pregunta"])
        fragmentos = [r.fragmento for r in resultados]
        if max(r.similitud for r in resultados) < config.umbral:
            respuesta = mensajes.FUERA_DE_ALCANCE
        else:
            respuesta = rag.responder(caso["pregunta"], fragmentos, claude, bocadillo)
        rechazada = respuesta in (mensajes.FUERA_DE_ALCANCE, mensajes.SIN_INFORMACION)
        fila = {"pregunta": caso["pregunta"], "ajena": not caso["libro"], "rechazada": rechazada}
        fila["respuesta"] = respuesta
        if caso["libro"] and not rechazada:
            partes = (
                construir_contexto(fragmentos),
                etiqueta("pregunta", caso["pregunta"]),
                etiqueta("respuesta", respuesta),
            )
            fila |= claude.consultar("fidelidad", "\n".join(partes), Juicio).model_dump()
        detalle.append(fila)

    dentro = [f for f in detalle if not f["ajena"]]
    fuera = [f for f in detalle if f["ajena"]]
    contestadas = [f for f in dentro if not f["rechazada"]]
    metricas = {
        "validas_contestadas": f"{len(contestadas)}/{len(dentro)}",
        "ajenas_rechazadas": f"{sum(f['rechazada'] for f in fuera)}/{len(fuera)}",
        "promedios_1_a_5": {
            a: round(sum(f[a] for f in contestadas) / len(contestadas), 2) if contestadas else None
            for a in ASPECTOS
        },
        "costo_usd": claude.costo_usd,
    }
    return metricas, detalle


def cargar_casos(nombre: str) -> list[dict]:
    """Lee un archivo de preguntas de esta carpeta."""
    return json.loads((CARPETA / nombre).read_text(encoding="utf-8"))


if __name__ == "__main__":
    configuracion = cargar_config()
    preguntas = cargar_casos("preguntas.json")
    indice = cargar_buscador()
    informe = {
        "basicas": evaluar_recuperacion(indice, preguntas, configuracion.umbral),
        "dificiles": evaluar_recuperacion(
            indice, cargar_casos("preguntas_dificiles.json"), configuracion.umbral
        ),
    }
    nombre = "resultados"
    if "--api" in sys.argv:
        if not configuracion.clave_api:
            sys.exit("Falta ANTHROPIC_API_KEY en .env")
        usar_bocadillo = "--bocadillo" in sys.argv
        nombre = "resultados_api_bocadillo" if usar_bocadillo else "resultados_api"
        informe["respuestas"], informe["detalle"] = evaluar_respuestas(
            indice, preguntas, configuracion, usar_bocadillo
        )
    salida = CARPETA / f"{nombre}.json"
    salida.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in informe.items() if k != "detalle"}, indent=2))
