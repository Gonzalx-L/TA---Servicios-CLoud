"""Sustitutos para probar sin red ni clave."""


class ClaudeFalso:
    """Devuelve las salidas indicadas, en orden, y recuerda las llamadas."""

    tokens_prompt = 100
    tokens_respuesta = 20
    costo_usd = 0.0004
    latencia_ms = 5

    def __init__(self, *salidas):
        self.salidas = list(salidas)
        self.llamadas = []

    def consultar(self, prompt, mensaje, esquema):
        self.llamadas.append((prompt, mensaje))
        salida = self.salidas.pop(0)
        assert isinstance(salida, esquema)
        return salida
