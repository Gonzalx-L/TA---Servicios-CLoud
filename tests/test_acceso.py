from datetime import date

import pytest
from fastapi.testclient import TestClient

from src.api import crear_app
from src.config import Config


def _config(tmp_path, demo=True, codigo="secreto", limite=2):
    return Config(demo, codigo, frozenset(), limite, tmp_path / "acceso.json")


@pytest.fixture
def enviar(tmp_path):
    cliente = TestClient(crear_app(_config(tmp_path)))

    def _enviar(texto="", tipo="texto", usuario="1"):
        datos = {"usuario_id": usuario, "tipo": tipo, "texto": texto}
        return cliente.post("/telegram", json=datos).json()["mensaje"]

    return _enviar


def test_sin_autorizacion(enviar):
    assert "Acceso restringido" in enviar("/pregunta hola")
    assert "Acceso restringido" in enviar(tipo="adjunto")


def test_codigo_incorrecto_y_correcto(enviar):
    assert "Bienvenido" in enviar("/start malo")
    assert "Bienvenido" in enviar("/start ñandú")
    assert "Acceso autorizado" in enviar("/start secreto")
    assert "Modo demostración" in enviar("/resumen delimitadores")
    assert "Acceso restringido" in enviar("/temas", usuario="2")


def test_adjunto_no_consume(enviar):
    enviar("/start secreto")
    assert "archivos adjuntos" in enviar(tipo="adjunto")
    assert "1/2" in enviar("¿qué es few-shot?")


def test_limite_diario(enviar):
    enviar("/start secreto")
    enviar("/tono bien")
    assert "2/2" in enviar("/quiz principios")
    assert "Límite diario" in enviar("/pregunta otra")


def test_formato_no_consume(enviar):
    enviar("/start secreto")
    assert "Formato incorrecto" in enviar("/resumen")
    assert "1/2" in enviar("/resumen@mi_bot delimitadores")


def test_sin_codigo_configurado_nadie_entra(tmp_path):
    cliente = TestClient(crear_app(_config(tmp_path, codigo="")))
    datos = {"usuario_id": "1", "texto": "/start x"}
    assert "Bienvenido" in cliente.post("/telegram", json=datos).json()["mensaje"]


def test_fallo_no_consume(tmp_path):
    cliente = TestClient(crear_app(_config(tmp_path, demo=False, limite=1)))
    for texto in ("/start secreto", "/pregunta a", "/pregunta b"):
        mensaje = cliente.post("/telegram", json={"usuario_id": "1", "texto": texto}).json()
    assert "no disponible" in mensaje["mensaje"]


def test_limite_se_reinicia_al_dia_siguiente(tmp_path):
    from src.acceso import ControlAcceso

    dia = [date(2026, 11, 28)]
    acceso = ControlAcceso(tmp_path / "a.json", "c", 1, hoy=lambda: dia[0])
    assert acceso.reservar("1") == 1
    assert acceso.reservar("1") is None
    dia[0] = date(2026, 11, 29)
    assert acceso.reservar("1") == 1
