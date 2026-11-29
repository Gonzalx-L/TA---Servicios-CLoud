"""Sube resúmenes e informe al bucket privado. Los libros nunca se suben.

Uso: python -m src.s3            (resúmenes e informe)
     python -m src.s3 --indice   (añade el índice, que contiene el texto de los libros)
"""

import os
import sys
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv

from src.config import RAIZ

_GRUPOS = [("notas/resumenes", "*.md", "resumenes"), ("informe", "*.pdf", "informe")]
_INDICE = [("data/indice", "*.jsonl", "indice"), ("data/indice", "*.npz", "indice")]


def archivos(raiz: Path, incluir_indice: bool = False) -> list[tuple[Path, str]]:
    """Pares (archivo local, clave en el bucket)."""
    grupos = _GRUPOS + (_INDICE if incluir_indice else [])
    return [
        (ruta, f"{destino}/{ruta.name}")
        for carpeta, patron, destino in grupos
        for ruta in sorted((raiz / carpeta).glob(patron))
    ]


def crear_cliente():
    """Usa solo las claves de `.env`, nunca el perfil de AWS configurado en el PC."""
    load_dotenv(RAIZ / ".env")
    clave = os.getenv("AWS_ACCESS_KEY_ID", "").strip()
    secreto = os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    if not clave or not secreto:
        raise ValueError("Faltan AWS_ACCESS_KEY_ID y AWS_SECRET_ACCESS_KEY en .env")
    return boto3.client(
        "s3",
        aws_access_key_id=clave,
        aws_secret_access_key=secreto,
        region_name=os.getenv("AWS_REGION") or "us-east-1",
    )


def subir(cliente, bucket: str, pares: list[tuple[Path, str]]) -> int:
    """Sube cada archivo y devuelve cuántos fueron."""
    for ruta, destino in pares:
        cliente.upload_file(str(ruta), bucket, destino)
        print(f"s3://{bucket}/{destino}")
    return len(pares)


if __name__ == "__main__":
    try:
        s3 = crear_cliente()
        nombre = os.getenv("S3_BUCKET", "").strip()
        if not nombre:
            raise ValueError("Falta S3_BUCKET en .env")
        total = subir(s3, nombre, archivos(RAIZ, "--indice" in sys.argv))
    except (ValueError, BotoCoreError, ClientError, boto3.exceptions.S3UploadFailedError) as e:
        sys.exit(f"No se pudo subir: {e}")
    print(f"Listo: {total} archivos")
