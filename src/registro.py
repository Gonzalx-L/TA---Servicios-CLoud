"""Registro de uso en JSON Lines y estadísticas para el informe.

Ver estadísticas: python -m src.registro
"""

import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from src.config import RAIZ

RUTA = RAIZ / "logs" / "metricas.jsonl"


def registrar(ruta: Path, usuario: str, comando: str, consulta: str, **datos) -> None:
    """Añade una línea. El usuario se guarda como hash corto, no como ID."""
    linea = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "usuario": hashlib.sha256(usuario.encode()).hexdigest()[:10],
        "comando": comando,
        "consulta": consulta[:100],
        **datos,
    }
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("a", encoding="utf-8") as archivo:
        archivo.write(json.dumps(linea, ensure_ascii=False) + "\n")


def estadisticas(ruta: Path = RUTA) -> dict:
    """Totales y promedios por comando."""
    if not ruta.exists():
        return {}
    registros = [json.loads(x) for x in ruta.read_text(encoding="utf-8").splitlines() if x]
    if not registros:
        return {}
    comandos = {}
    for nombre in sorted({r["comando"] for r in registros}):
        grupo = [r for r in registros if r["comando"] == nombre]
        comandos[nombre] = {
            "consultas": len(grupo),
            "costo_usd": round(sum(r["costo_usd"] or 0 for r in grupo), 6),
            "latencia_media_ms": round(sum(r["latencia_total_ms"] for r in grupo) / len(grupo)),
        }
    citas = Counter(c for r in registros for c in r["citas"])
    return {
        "consultas": len(registros),
        "desde_cache": sum(r["desde_cache"] for r in registros),
        "sin_precio_conocido": sum(r["costo_usd"] is None for r in registros),
        "costo_total_usd": round(sum(r["costo_usd"] or 0 for r in registros), 6),
        "por_comando": comandos,
        "citas_frecuentes": citas.most_common(10),
    }


if __name__ == "__main__":
    print(json.dumps(estadisticas(), ensure_ascii=False, indent=2))
