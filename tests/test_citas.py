import pytest

from src.citas import validar_citas
from src.esquemas import Fragmento

FRAGMENTOS = [
    Fragmento(id=str(p), libro="ChatGPT: prompts", pagina=p, texto="...") for p in (28, 29, 30)
]


@pytest.mark.parametrize("cita", ["p. 28", "p. 28-30", "p. 28–29"])
def test_citas_respaldadas(cita):
    resultado = validar_citas(f"Texto [ChatGPT: prompts, {cita}]", FRAGMENTOS)
    assert resultado.validas
    assert len(resultado.citas_encontradas) == 1


@pytest.mark.parametrize(
    "cita",
    [
        "[Libro Falso, p. 28]",
        "[ChatGPT: prompts, p. 999]",
        "[ChatGPT: prompts, p. 28-32]",
        "[ChatGPT: prompts, p. 30-28]",
        "[ChatGPT: prompts, p. 1-999999999]",
        "[ChatGPT: prompts, pp. 28]",
        "[ChatGPT: prompts, p. 28, 99]",
    ],
)
def test_citas_invalidas(cita):
    resultado = validar_citas(f"Algo {cita}", FRAGMENTOS)
    assert not resultado.validas
    assert resultado.citas_invalidas == [cita]


def test_una_invalida_invalida_la_respuesta():
    texto = "A [ChatGPT: prompts, p. 28] B [ChatGPT: prompts, p. 99]"
    assert not validar_citas(texto, FRAGMENTOS).validas


def test_sin_citas_no_es_valida():
    resultado = validar_citas("Respuesta sin fuentes", FRAGMENTOS)
    assert not resultado.validas
    assert resultado.advertencias


def test_citas_por_capitulo():
    capitulos = [Fragmento(id="c", libro="Libro", capitulo=5, texto="...")]
    assert validar_citas("A [Libro, cap. 5]", capitulos).validas
    assert not validar_citas("A [Libro, cap. 6]", capitulos).validas
    assert not validar_citas("A [Libro, p. 5]", capitulos).validas
