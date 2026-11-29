from eval.diagnostico_audio import errores, palabras


def test_las_tildes_y_la_puntuacion_no_son_errores():
    assert palabras("¿Para qué sirve?") == palabras("para que sirve.")


def test_distancia_por_palabras():
    assert errores(["a", "b", "c"], ["a", "b", "c"]) == 0
    assert errores(["a", "b", "c"], ["a", "x", "c"]) == 1
    assert errores(["a", "b"], ["a", "y", "b"]) == 1
    assert errores(["a", "b"], []) == 2
