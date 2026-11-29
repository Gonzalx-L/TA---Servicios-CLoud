import json

from eval.pruebas import CARPETA, bajar_titulos, comparacion, cumple, informe, metricas


def test_cumple_exige_todo_lo_esperado():
    caso = {"contiene": ["Sentimiento: Negativo"], "transcripcion_contiene": "hola"}
    assert cumple(caso, "sentimiento: negativo", "Hola")
    assert not cumple(caso, "Sentimiento: Neutro", "Hola")
    assert not cumple(caso, "Sentimiento: Negativo", "adiós")


def test_bajar_titulos_respeta_el_codigo():
    texto = "# A\n```text\n# no tocar\n```\n## B"
    assert bajar_titulos(texto) == ["## A", "```text", "# no tocar", "```", "### B"]


def test_metricas_suman_y_no_inventan_costos():
    base = {
        "tokens_prompt": 10,
        "tokens_respuesta": 2,
        "costo_usd": 0.5,
        "relevancia_maxima": None,
        "desde_cache": False,
    }
    assert metricas([base, base])["costo_usd"] == 1.0
    assert metricas([base, base | {"costo_usd": None}])["costo_usd"] is None
    assert metricas([])["tokens_entrada"] == 0


def test_comparacion_de_rondas_no_oculta_fallos():
    antes = [{"id": 1, "nombre": "A", "cumple": False, "mensaje": "ℹ️ Tema no encontrado"}]
    ahora = [
        antes[0] | {"cumple": True, "mensaje": "ok"},
        {"id": 2, "nombre": "B", "cumple": False, "mensaje": "otra cosa"},
    ]
    texto = "\n".join(comparacion(antes, ahora))
    assert "| 1 | A | No (rechazó sin responder) | Sí |" in texto
    assert "| 2 | B | no existía | No |" in texto
    assert "| **Total** |  | **0/1** | **1/2** |" in texto


def test_hay_once_casos_y_el_informe_los_muestra():
    casos = json.loads((CARPETA / "casos_pruebas.json").read_text(encoding="utf-8"))
    assert [c["id"] for c in casos] == list(range(1, 12))
    fila = casos[0] | {
        "mensaje": "ok",
        "transcripcion": "",
        "cumple": False,
        "segundos": 1.0,
        "tokens_entrada": 1,
        "tokens_salida": 1,
        "costo_usd": None,
        "relevancia": None,
        "desde_cache": False,
    }
    texto = informe({"fecha": "hoy", "resultados": [fila]})
    assert "0/1" in texto and "**No**" in texto and "sin dato" in texto
