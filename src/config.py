"""Configuración leída de variables de entorno."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    """Parámetros del servicio."""

    modo_demo: bool
    codigo_invitacion: str
    usuarios_permitidos: frozenset[str]
    limite_diario: int
    ruta_estado: Path
    modelo: str = "claude-sonnet-5-5"
    umbral: float = 0.40
    clave_api: str = field(default="", repr=False)
    ruta_registro: Path = RAIZ / "logs" / "metricas.jsonl"
    ruta_notas: Path = RAIZ / "notas" / "resumenes"


def cargar_config() -> Config:
    """Carga `.env` (si existe) y construye la configuración."""
    load_dotenv(RAIZ / ".env")
    usuarios = os.getenv("TELEGRAM_USUARIOS_PERMITIDOS", "")
    return Config(
        modo_demo=os.getenv("MODO_DEMO", "false").strip().lower() == "true",
        codigo_invitacion=os.getenv("CODIGO_INVITACION", "").strip(),
        usuarios_permitidos=frozenset(u.strip() for u in usuarios.split(",") if u.strip()),
        limite_diario=int(os.getenv("LIMITE_CONSULTAS_DIA") or 10),
        ruta_estado=RAIZ / "data" / "estado" / "acceso.json",
        modelo=os.getenv("CLAUDE_MODEL") or "claude-sonnet-5-5",
        umbral=float(os.getenv("UMBRAL_RELEVANCIA") or 0.40),
        clave_api=os.getenv("ANTHROPIC_API_KEY", "").strip(),
    )
