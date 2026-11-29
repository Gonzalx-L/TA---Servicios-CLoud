import numpy as np

from eval.explicar_rag import fusionar, posiciones
from src.busqueda import Buscador, crear_vectores
from src.esquemas import Fragmento


def test_posiciones_descartan_puntajes_nulos():
    puntajes = np.array([0.0, 2.0, 1.0])
    assert posiciones(puntajes) == {1: 1, 2: 2, 0: 3}
    assert posiciones(puntajes, solo_positivos=True) == {1: 1, 2: 2}


def test_fusion_coincide_con_el_buscador():
    """La explicación debe ordenar igual que la búsqueda real."""

    def codificar(textos):
        v = np.array([[t.count("gato") + 0.1, t.count("perro") + 0.1] for t in textos])
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    textos = ("perro perro", "gato gato", "ave", "gato perro", "pez")
    fragmentos = [Fragmento(id=t, libro="L", capitulo=1, texto=t) for t in textos]
    buscador = Buscador(fragmentos, *crear_vectores(fragmentos, codificar), codificar)
    similitud = buscador.vectores @ codificar(["gato"])[0]
    palabras = buscador.bm25.get_scores(["gato"])
    filas = fusionar(posiciones(similitud), posiciones(palabras, solo_positivos=True), 3)
    esperado = [r.similitud for r in buscador.buscar("gato", 3)]
    assert [similitud[f["indice"]] for f in filas] == esperado
