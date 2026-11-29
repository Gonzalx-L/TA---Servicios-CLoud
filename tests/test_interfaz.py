import base64
import io
import json
import wave

import httpx
import pytest
from fastapi.testclient import TestClient
from faster_whisper.audio import decode_audio
from pypdf import PdfReader

from src import interfaz, transcripcion
from src.config import RAIZ, Config
from src.esquemas import ConsultaInterfaz
from src.exportar_pdf import exportar
from src.llm import NoDisponible
from src.web import crear_app

AUDIO = base64.b64encode(b"audio").decode()
CLAVE = ("docente", "secreta")


@pytest.fixture
def config(tmp_path):
    return Config(True, "c", frozenset(), 5, tmp_path / "a.json", ruta_registro=tmp_path / "m")


def _atender(config, **datos):
    return interfaz.atender_interfaz(ConsultaInterfaz(**datos), config)


def test_audio_se_transcribe_y_se_responde(config, monkeypatch):
    monkeypatch.setattr(interfaz, "transcribir", lambda audio: "¿qué es few-shot?")
    respuesta = _atender(config, audio_base64=AUDIO)
    assert respuesta.transcripcion == "¿qué es few-shot?"
    assert "demostración" in respuesta.mensaje


@pytest.mark.parametrize("audio", ["no es base64 %%", ""])
def test_entrada_invalida_o_vacia(config, audio):
    mensaje = _atender(config, audio_base64=audio).mensaje
    assert "No pude usar ese audio" in mensaje or "Escribe una consulta" in mensaje


def test_audio_sin_palabras(config, monkeypatch):
    monkeypatch.setattr(interfaz, "transcribir", lambda audio: "")
    assert "No se escuchó" in _atender(config, audio_base64=AUDIO).mensaje


def test_fallo_del_servicio(config, monkeypatch):
    def fallar(*_):
        raise NoDisponible("x")

    monkeypatch.setattr(interfaz, "ejecutar", fallar)
    assert "no disponible" in _atender(config, texto="hola").mensaje


class _Modelo:
    def __init__(self, duracion):
        self.duracion = duracion

    def transcribe(self, *_, **__):
        segmento = type("S", (), {"text": " hola "})()
        datos = type("D", (), {"duration": self.duracion})()
        return [segmento, segmento], datos


def test_transcribir_une_segmentos_y_limita():
    assert transcripcion.transcribir(b"x", _Modelo(10)) == "hola hola"
    with pytest.raises(ValueError, match="5 minutos"):
        transcripcion.transcribir(b"x", _Modelo(301))
    with pytest.raises(ValueError, match="10 MB"):
        transcripcion.transcribir(b"", _Modelo(1))


def test_whisper_puede_decodificar_audio_real():
    """Sin modelo ni red: detecta incompatibilidades entre faster-whisper y PyAV."""
    archivo = io.BytesIO()
    with wave.open(archivo, "wb") as onda:
        onda.setnchannels(1)
        onda.setsampwidth(2)
        onda.setframerate(8000)
        onda.writeframes(b"\x00\x00" * 8000)
    archivo.seek(0)
    assert len(decode_audio(archivo, sampling_rate=16000)) == pytest.approx(16000, abs=200)


def test_web_exige_contrasena(config, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("JARVIS", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("codigo", encoding="utf-8")
    cliente = TestClient(crear_app("secreta", config, compilada=dist))
    assert cliente.get("/assets/app.js").status_code == 401
    assert cliente.get("/assets/app.js", auth=CLAVE).text == "codigo"
    assert cliente.get("/assets/..%2Findex.html", auth=CLAVE).status_code == 404
    sin_compilar = TestClient(crear_app("secreta", config, compilada=tmp_path / "no"))
    assert sin_compilar.get("/", auth=CLAVE).status_code == 503
    assert cliente.get("/").status_code == 401
    local = TestClient(crear_app("", config, compilada=dist))
    assert local.get("/").status_code == 200
    assert cliente.get("/", auth=("docente", "otra")).status_code == 401
    assert cliente.post("/api/consulta", json={"texto": "x"}).status_code == 401
    assert "JARVIS" in cliente.get("/", auth=CLAVE).text


def test_web_rechaza_lo_que_no_es_json(config):
    cliente = TestClient(crear_app("secreta", config))
    respuesta = cliente.post(
        "/api/consulta",
        content='{"texto":"x"}',
        headers={"content-type": "text/plain"},
        auth=CLAVE,
    )
    assert respuesta.status_code in (415, 422)


def test_web_pasa_por_n8n(config):
    recibidos = []

    def n8n(peticion):
        recibidos.append(json.loads(peticion.content))
        return httpx.Response(200, json={"mensaje": "desde n8n"})

    app = crear_app("secreta", config, "http://n8n/webhook/asistente", httpx.MockTransport(n8n))
    respuesta = TestClient(app).post("/api/consulta", json={"texto": "hola"}, auth=CLAVE)
    assert respuesta.json() == {"mensaje": "desde n8n", "transcripcion": "", "consulta": ""}
    assert recibidos[0]["comando"] == "pregunta"


def test_web_informa_si_n8n_falla(config):
    caido = httpx.MockTransport(lambda _: httpx.Response(404))
    app = crear_app("secreta", config, "http://n8n/webhook/x", caido)
    respuesta = TestClient(app).post("/api/consulta", json={"texto": "a"}, auth=CLAVE)
    assert respuesta.status_code == 502


def test_flujo_web_de_n8n():
    flujo = json.loads((RAIZ / "n8n" / "flujo_web.json").read_text(encoding="utf-8"))
    nombres = {n["name"] for n in flujo["nodes"]}
    assert set(flujo["connections"]) <= nombres
    assert all("credentials" not in n for n in flujo["nodes"])


def test_exportar_pdf(tmp_path):
    (tmp_path / "a.md").write_text("📄 Resumen: <ñandú>\n\n1. Idea → [L, cap. 1]", "utf-8")
    (tmp_path / "b.md").write_text("📄 Otro", "utf-8")
    salida = tmp_path / "r.pdf"
    assert exportar(tmp_path, salida) == 2
    paginas = PdfReader(salida).pages
    assert len(paginas) == 2
    assert "<ñandú>" in paginas[0].extract_text()
    with pytest.raises(FileNotFoundError):
        exportar(tmp_path / "vacia", salida)
