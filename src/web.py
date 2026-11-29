"""Interfaz web con contraseña. Envía cada consulta a n8n.

Uso: python -m src.web   (requiere WEB_PASSWORD; usuario: docente)

Con N8N_WEBHOOK_URL vacío atiende las consultas sin pasar por n8n.
"""

import hmac
import os
import sys
from pathlib import Path

import httpx
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from src.config import RAIZ, Config, cargar_config
from src.esquemas import ConsultaInterfaz, RespuestaInterfaz
from src.interfaz import atender_interfaz

# Interfaz de React compilada con `npm run build` (carpeta frontend/).
COMPILADA = RAIZ / "frontend" / "dist"
USUARIO = "docente"


def crear_app(
    clave: str,
    config: Config,
    webhook: str = "",
    transporte: httpx.BaseTransport | None = None,
    compilada: Path = COMPILADA,
) -> FastAPI:
    """Construye la web. `transporte` permite sustituir a n8n en las pruebas."""
    if not clave:
        raise ValueError("La interfaz necesita una contraseña")
    basica = HTTPBasic()

    def autenticar(datos: HTTPBasicCredentials = Depends(basica)) -> None:  # noqa: B008
        usuario_ok = hmac.compare_digest(datos.username.encode(), USUARIO.encode())
        clave_ok = hmac.compare_digest(datos.password.encode(), clave.encode())
        if not (usuario_ok and clave_ok):
            raise HTTPException(401, "Acceso restringido", {"WWW-Authenticate": "Basic"})

    app = FastAPI(dependencies=[Depends(autenticar)], docs_url=None, openapi_url=None)

    @app.get("/")
    def inicio() -> FileResponse:
        pagina = compilada / "index.html"
        if not pagina.is_file():
            raise HTTPException(503, "Compila la interfaz: npm run build en frontend/")
        return FileResponse(pagina)

    # Ruta propia (y no un montaje estático) para que también exija la contraseña.
    @app.get("/assets/{nombre}")
    def recurso(nombre: str) -> FileResponse:
        archivo = compilada / "assets" / Path(nombre).name
        if not archivo.is_file():
            raise HTTPException(404, "No existe")
        return FileResponse(archivo)

    @app.post("/api/consulta")
    def consulta(datos: ConsultaInterfaz, peticion: Request) -> RespuestaInterfaz:
        # Exigir JSON impide que otra página envíe formularios con la sesión del navegador.
        if not peticion.headers.get("content-type", "").startswith("application/json"):
            raise HTTPException(415, "Se esperaba JSON")
        if not webhook:
            return atender_interfaz(datos, config)
        try:
            with httpx.Client(timeout=300, transport=transporte) as cliente:
                respuesta = cliente.post(webhook, json=datos.model_dump())
            respuesta.raise_for_status()
            return RespuestaInterfaz.model_validate(respuesta.json())
        except (httpx.HTTPError, ValueError) as error:
            raise HTTPException(502, "n8n no respondió. ¿Está activo el flujo?") from error

    return app


if __name__ == "__main__":
    configuracion = cargar_config()
    contrasena = os.getenv("WEB_PASSWORD", "").strip()
    if not contrasena:
        sys.exit("Define WEB_PASSWORD en .env (usuario: docente).")
    uvicorn.run(
        crear_app(contrasena, configuracion, os.getenv("N8N_WEBHOOK_URL", "").strip()),
        host=os.getenv("WEB_HOST") or "127.0.0.1",
        port=7860,
    )
