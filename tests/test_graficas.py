from eval.graficas import graficas_de_uso, leer_registros, promedios


def _registro(comando, costo, cache=False):
    return {
        "timestamp": "2026-11-29T10:00:00",
        "comando": comando,
        "costo_usd": costo,
        "latencia_total_ms": 1500,
        "desde_cache": cache,
    }


def test_sin_registros_no_se_inventan_graficas(tmp_path):
    assert leer_registros(tmp_path / "no.jsonl") == []
    assert graficas_de_uso([], tmp_path) == []
    assert graficas_de_uso([_registro("tono", 0.0, cache=True)], tmp_path) == []


def test_promedios_ignoran_costos_desconocidos():
    registros = [_registro("quiz", 0.2), _registro("quiz", None), _registro("quiz", 0.4)]
    resultado = promedios(registros, "comando", lambda r: r["costo_usd"])
    assert round(resultado["quiz"], 3) == 0.3


def test_genera_las_graficas_de_uso(tmp_path):
    creadas = graficas_de_uso([_registro("tono", 0.001)], tmp_path)
    assert len(creadas) == 3
    assert all(r.stat().st_size > 0 for r in creadas)


def test_sin_precio_solo_hay_latencia(tmp_path):
    creadas = graficas_de_uso([_registro("tono", None)], tmp_path)
    assert [r.name for r in creadas] == ["latencia_por_comando.png"]
