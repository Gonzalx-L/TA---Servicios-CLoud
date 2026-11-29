"""API HTTP que usan n8n y la interfaz web.

No autentica a quien la llama: debe escuchar solo en local o en la red interna.
"""

from fastapi import FastAPI, HTTPException

from src.acceso import ControlAcceso
from src.config import Config, cargar_config
from src.esquemas import (
    Consulta,
    ConsultaInterfaz,
    MensajeTelegram,
    Respuesta,
    RespuestaInterfaz,
)
from src.interfaz import atender_interfaz
from src.llm import NoDisponible
from src.servicio import atender, ejecutar


def crear_app(config: Config | None = None) -> FastAPI:
    """Construye la aplicación con la configuración indicada."""
    config = config or cargar_config()
    acceso = ControlAcceso(
        config.ruta_estado,
        config.codigo_invitacion,
        config.limite_diario,
        config.usuarios_permitidos,
    )
    app = FastAPI(title="Asistente RAG de ingeniería de prompts")

    @app.get("/salud")
    def salud() -> dict:
        return {"estado": "ok", "modo_demo": config.modo_demo}

    @app.post("/telegram")
    def telegram(entrada: MensajeTelegram) -> Respuesta:
        return Respuesta(mensaje=atender(entrada, acceso, config))

    @app.post("/interfaz")
    def interfaz(datos: ConsultaInterfaz) -> RespuestaInterfaz:
        return atender_interfaz(datos, config)

    @app.post("/consulta")
    def consulta(datos: Consulta) -> Respuesta:
        try:
            mensaje, _ = ejecutar(datos.comando, datos.texto, config)
            return Respuesta(mensaje=mensaje)
        except NoDisponible as error:
            raise HTTPException(503, "Función todavía no disponible") from error

    return app


app = crear_app()
