"""Modelos Pydantic compartidos."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Comando = Literal["pregunta", "resumen", "glosario", "tono", "quiz"]


class Fragmento(BaseModel):
    """Trozo de un libro con su origen: página (PDF) o capítulo (Markdown)."""

    id: str
    libro: str
    pagina: int | None = Field(default=None, ge=1)
    capitulo: int | None = Field(default=None, ge=1)
    texto: str = Field(min_length=1)
    titulo: str = ""

    @model_validator(mode="after")
    def _un_solo_origen(self):
        if (self.pagina is None) == (self.capitulo is None):
            raise ValueError("Indica página o capítulo, solo uno de los dos")
        return self


class ValidacionCitas(BaseModel):
    """Resultado de comprobar las citas de una respuesta."""

    validas: bool
    citas_encontradas: list[str]
    citas_invalidas: list[str]
    advertencias: list[str]


class MensajeTelegram(BaseModel):
    """Mensaje entrante que reenvía n8n."""

    usuario_id: str = Field(min_length=1)
    tipo: Literal["texto", "voz", "adjunto"] = "texto"
    texto: str = Field(default="", max_length=4096)


class Consulta(BaseModel):
    """Consulta desde la interfaz web."""

    comando: Comando
    texto: str = Field(min_length=1, max_length=4096)


class Respuesta(BaseModel):
    """Respuesta de texto del servicio."""

    mensaje: str


class Turno(BaseModel):
    """Una pregunta anterior y su respuesta."""

    pregunta: str = Field(min_length=1, max_length=4096)
    respuesta: str = Field(max_length=2000)


class ConsultaInterfaz(BaseModel):
    """Consulta de la interfaz web: texto o audio codificado en base64."""

    comando: Literal["pregunta", "resumen", "glosario", "tono", "quiz", "temas"] = "pregunta"
    texto: str = Field(default="", max_length=4096)
    # 10 MB de audio ocupan unos 14 millones de caracteres en base64.
    audio_base64: str = Field(default="", max_length=14_000_000)
    historial: list[Turno] = Field(default_factory=list, max_length=3)


class RespuestaInterfaz(Respuesta):
    """Respuesta para la interfaz web."""

    transcripcion: str = ""
    # Consulta realmente buscada: puede diferir del texto si se usó la memoria.
    consulta: str = ""
