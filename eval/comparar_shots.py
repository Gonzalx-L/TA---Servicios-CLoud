"""Compara zero, one y few-shot en la misma tarea de sentimiento.

Uso: python -m eval.comparar_shots   (llama a Claude; tiene costo)
"""

import json
import sys
from pathlib import Path

import anthropic

from src import tono
from src.config import cargar_config
from src.llm import Claude

CARPETA = Path(__file__).parent
VARIANTES = {"zero_shot": 0, "one_shot": 1, "few_shot": 3}
CLASES = ("positivo", "negativo", "neutro")


def metricas(pares: list[tuple[str, str]]) -> dict:
    """Matriz de confusión y precisión, recall y F1 a partir de pares (esperado, obtenido)."""
    matriz = {real: {visto: 0 for visto in CLASES} for real in CLASES}
    for esperado, obtenido in pares:
        matriz[esperado][obtenido] += 1
    por_clase = {}
    for clase in CLASES:
        aciertos = matriz[clase][clase]
        predichos = sum(matriz[real][clase] for real in CLASES)
        reales = sum(matriz[clase].values())
        precision = aciertos / predichos if predichos else 0.0
        recall = aciertos / reales if reales else 0.0
        suma = precision + recall
        f1 = 2 * precision * recall / suma if suma else 0.0
        por_clase[clase] = {"precision": precision, "recall": recall, "f1": f1}
    return {
        "matriz": matriz,
        "por_clase": por_clase,
        "f1_macro": sum(m["f1"] for m in por_clase.values()) / len(CLASES),
    }


def _fila(*celdas) -> str:
    return "| " + " | ".join(map(str, celdas)) + " |"


def detalle(nombre: str, resultado: dict) -> list[str]:
    """Tablas Markdown de una variante."""
    lineas = ["", f"## {nombre}", "", _fila("Real \\ Predicho", *CLASES), _fila(*["---"] * 4)]
    lineas += [_fila(real, *resultado["matriz"][real].values()) for real in CLASES]
    lineas += ["", _fila("Clase", "Precisión", "Recall", "F1"), _fila(*["---"] * 4)]
    for clase, m in resultado["por_clase"].items():
        lineas.append(_fila(clase, *(f"{v:.2f}" for v in m.values())))
    return lineas


def comparar(casos: list[dict], crear_claude) -> str:
    """Informe Markdown con aciertos, F1, tokens, costo, matrices y errores."""
    columnas = ("Variante", "Ejemplos", "Aciertos", "F1 macro", "Tokens de entrada", "Costo USD")
    resumen = [_fila(*columnas), _fila(*["---"] * len(columnas))]
    detalles, errores = [], []
    for nombre, ejemplos in VARIANTES.items():
        claude = crear_claude()
        pares = []
        for caso in casos:
            obtenido = tono.analizar(caso["texto"], claude, nombre).sentimiento
            pares.append((caso["esperado"], obtenido))
            if obtenido != caso["esperado"]:
                errores.append(f"- {nombre}: «{caso['texto']}» → {obtenido}")
        resultado = metricas(pares)
        aciertos = sum(a == b for a, b in pares)
        costo = "sin dato" if claude.costo_usd is None else f"{claude.costo_usd:.5f}"
        resumen.append(
            _fila(
                nombre,
                ejemplos,
                f"{aciertos}/{len(casos)}",
                f"{resultado['f1_macro']:.2f}",
                claude.tokens_prompt,
                costo,
            )
        )
        detalles += detalle(nombre, resultado)
    final = ["", "## Errores", *(errores or ["Ninguno."])]
    return "\n".join(resumen + detalles + final) + "\n"


if __name__ == "__main__":
    config = cargar_config()
    if not config.clave_api:
        sys.exit("Falta ANTHROPIC_API_KEY en .env")
    # Con --dificiles usa textos con ironía, negaciones y opiniones citadas.
    sufijo = "_dificiles" if "--dificiles" in sys.argv else ""
    ruta = CARPETA / f"textos_sentimiento{sufijo}.json"
    casos = json.loads(ruta.read_text(encoding="utf-8"))
    cliente = anthropic.Anthropic(api_key=config.clave_api, timeout=90)
    tabla = comparar(casos, lambda: Claude(cliente, config.modelo))
    (CARPETA / f"resultados_shots{sufijo}.md").write_text(tabla, encoding="utf-8")
    print(tabla)
