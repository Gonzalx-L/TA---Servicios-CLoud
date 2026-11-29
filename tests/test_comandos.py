import json
from types import SimpleNamespace

import numpy as np
import pytest

from src import glosario, mensajes, quiz, resumen, servicio, temas
from src.busqueda import Buscador, crear_vectores
from src.config import RAIZ, Config
from src.esquemas import Fragmento
from src.ingesta import fragmentos_de_capitulos
from src.llm import Claude
from src.rag import SalidaRAG
from src.registro import estadisticas
from tests.dobles import ClaudeFalso

FRAGMENTO = Fragmento(id="1", libro="Libro", capitulo=2, texto="gato")
BUENA, MALA = "[Libro, cap. 2]", "[Libro, cap. 9]"


def _puntos(*pares):
    return resumen.Puntos(puntos=[resumen.Punto(texto=t, cita=c) for t, c in pares])


def test_resumen_descarta_citas_falsas_y_puntos_no_verificados(tmp_path):
    claude = ClaudeFalso(
        _puntos(("a", BUENA), ("inventado", MALA)),
        _puntos(("uno", BUENA), ("dos", BUENA), ("tres", MALA)),
        resumen.Verificacion(respaldados=[1, 7]),
    )
    texto = resumen.responder("../Tema raro", [FRAGMENTO], claude, tmp_path)
    assert "uno" in texto
    assert "dos" not in texto and "tres" not in texto
    assert "inventado" not in claude.llamadas[1][1]
    assert [r.name for r in tmp_path.iterdir()] == ["tema-raro.md"]


def test_resumen_sin_ideas_no_sigue_la_cadena(tmp_path):
    claude = ClaudeFalso(_puntos())
    assert resumen.responder("x", [FRAGMENTO], claude, tmp_path) == mensajes.SIN_INFORMACION
    assert len(claude.llamadas) == 1


@pytest.mark.parametrize("cita,visible", [(BUENA, True), (MALA, False), ("sin cita", False)])
def test_glosario_y_quiz_exigen_cita(cita, visible):
    termino = glosario.Termino(termino="Prompt", definicion="d", cita=cita)
    item = quiz.Item(pregunta="Prompt", respuesta="r", cita=cita)
    casos = (
        (glosario, glosario.Glosario(terminos=[termino])),
        (quiz, quiz.Quiz(preguntas=[item])),
    )
    for modulo, salida in casos:
        texto = modulo.responder("t", [FRAGMENTO], ClaudeFalso(salida))
        assert ("Prompt" in texto) is visible


def test_cada_comando_tiene_su_prompt():
    nombres = ("sistema", "resumen_extraer", "resumen_resumir", "resumen_verificar")
    for nombre in (*nombres, "glosario", "quiz", "tono"):
        assert (RAIZ / "prompts" / f"{nombre}.md").read_text(encoding="utf-8").strip()


def test_costo_segun_modelo():
    uso = SimpleNamespace(input_tokens=1_000_000, output_tokens=1_000_000)
    claude = Claude(None, "claude-sonnet-5-5")
    claude._contar("claude-sonnet-5-5", uso)
    assert claude.costo_usd == 12.0
    claude._contar("modelo-sin-precio", uso)
    assert claude.costo_usd is None


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    def codificar(textos):
        v = np.array([[t.count("gato") + 0.01, t.count("perro") + 0.01] for t in textos])
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    buscador = Buscador([FRAGMENTO], *crear_vectores([FRAGMENTO], codificar), codificar)
    salida = SalidaRAG(estado="respondida", respuesta=f"Un gato {BUENA}")
    claude = ClaudeFalso(salida)
    monkeypatch.setattr(servicio, "_buscador", lambda: (buscador, "v1"))
    monkeypatch.setattr(servicio, "Claude", lambda *_: claude)
    config = Config(
        False,
        "c",
        frozenset(),
        5,
        tmp_path / "acceso.json",
        umbral=0.5,
        clave_api="x",
        ruta_registro=tmp_path / "m.jsonl",
        ruta_notas=tmp_path,
    )
    return config, claude


def test_cache_evita_la_segunda_llamada(entorno):
    config, claude = entorno
    primera = servicio.ejecutar("pregunta", "gato", config, "123456789")
    assert servicio.ejecutar("pregunta", " gato ", config, "123456789") == primera
    assert len(claude.llamadas) == 1
    lineas = config.ruta_registro.read_text(encoding="utf-8").splitlines()
    registros = [json.loads(x) for x in lineas]
    assert [r["desde_cache"] for r in registros] == [False, True]
    assert registros[0]["citas"] == [BUENA]
    assert "123456789" not in lineas[0]
    assert estadisticas(config.ruta_registro)["consultas"] == 2


def test_bajo_el_umbral_no_llama_ni_cuenta(entorno):
    config, claude = entorno
    resultado = servicio.ejecutar("pregunta", "perro perro", config)
    assert resultado == (mensajes.FUERA_DE_ALCANCE, False)
    assert not claude.llamadas


def test_temas_salen_de_los_libros(tmp_path):
    fragmentos = fragmentos_de_capitulos("L", "Capítulo 1. Chatbots Chatbots\ntexto")
    ruta = tmp_path / "f.jsonl"
    ruta.write_text("".join(f.model_dump_json() + "\n" for f in fragmentos), encoding="utf-8")
    assert "1. Chatbots\n" in temas.listar(ruta)
    assert temas.listar(tmp_path / "no") == mensajes.TEMAS
