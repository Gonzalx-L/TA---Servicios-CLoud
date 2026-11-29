import json

import pytest

from eval.comparar_shots import VARIANTES, comparar, metricas
from eval.evaluar import CARPETA, posicion_correcta
from src import s3
from src.busqueda import Resultado
from src.config import RAIZ
from src.esquemas import Fragmento
from src.tono import Tono
from tests.dobles import ClaudeFalso


def test_s3_nunca_sube_libros_ni_el_indice_por_defecto(tmp_path):
    for ruta in ("data/libros/a.pdf", "data/indice/f.jsonl", "notas/resumenes/r.md"):
        (tmp_path / ruta).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / ruta).write_text("x")
    assert [d for _, d in s3.archivos(tmp_path)] == ["resumenes/r.md"]
    destinos = [d for _, d in s3.archivos(tmp_path, incluir_indice=True)]
    assert destinos == ["resumenes/r.md", "indice/f.jsonl"]


def test_s3_exige_claves_propias(monkeypatch):
    monkeypatch.setattr(s3, "load_dotenv", lambda *_: None)
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    with pytest.raises(ValueError):
        s3.crear_cliente()


def test_evaluacion_compara_libro_y_capitulo():
    caso = {"libro": "L", "capitulos": [2]}
    bueno = Resultado(Fragmento(id="1", libro="L", capitulo=2, texto="x"), 1.0)
    otro = Resultado(Fragmento(id="2", libro="M", capitulo=2, texto="x"), 1.0)
    assert posicion_correcta(caso, [otro, bueno]) == 2
    assert posicion_correcta(caso, [otro]) is None


def test_matriz_de_confusion_y_f1():
    pares = [("positivo", "positivo"), ("positivo", "neutro"), ("neutro", "neutro")]
    resultado = metricas(pares)
    assert resultado["matriz"]["positivo"]["neutro"] == 1
    assert resultado["por_clase"]["positivo"] == {
        "precision": 1.0,
        "recall": 0.5,
        "f1": pytest.approx(2 / 3),
    }
    assert resultado["por_clase"]["neutro"]["precision"] == 0.5
    assert resultado["por_clase"]["negativo"]["f1"] == 0.0
    assert resultado["f1_macro"] == pytest.approx(4 / 9)


def test_hay_veinte_preguntas_y_cinco_ajenas():
    casos = json.loads((CARPETA / "preguntas.json").read_text(encoding="utf-8"))
    assert len(casos) == 20
    assert sum(c["libro"] is None for c in casos) == 5


def test_comparacion_de_variantes():
    salida = Tono(sentimiento="neutro", justificacion="j")
    tabla = comparar([{"texto": "a", "esperado": "neutro"}], lambda: ClaudeFalso(salida))
    assert tabla.count("1/1") == 3
    for nombre in VARIANTES:
        assert (RAIZ / "prompts" / f"{nombre}.md").exists()


def test_flujo_de_n8n_es_valido_y_sin_secretos():
    flujo = json.loads((RAIZ / "n8n" / "flujo_telegram.json").read_text(encoding="utf-8"))
    nombres = {n["name"] for n in flujo["nodes"]}
    assert set(flujo["connections"]) <= nombres
    for salidas in flujo["connections"].values():
        assert all(d["node"] in nombres for rama in salidas["main"] for d in rama)
    assert all("credentials" not in n for n in flujo["nodes"])
