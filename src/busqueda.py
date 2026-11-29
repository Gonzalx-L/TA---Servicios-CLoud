"""Búsqueda híbrida: similitud de vectores y palabras clave (BM25), fusionadas por posición.

Construir el índice: python -m src.busqueda
Probar una consulta:  python -m src.busqueda "¿qué es few-shot?"
"""

import hashlib
import re
import sys
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from src.config import RAIZ
from src.esquemas import Fragmento

MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
RUTA_FRAGMENTOS = RAIZ / "data" / "indice" / "fragmentos.jsonl"
RUTA_VECTORES = RAIZ / "data" / "indice" / "vectores.npz"
# El modelo corta la entrada a 128 tokens: cada fragmento se indexa por ventanas.
PALABRAS_VENTANA = 80
PALABRAS_AVANCE = 60
K_FUSION = 60
CANDIDATOS = 30

_VACIAS = frozenset(
    "a al como con cual cuales cuando de del donde el ella en es esa ese eso esta este esto la las "
    "le lo los mas me mi no o para pero por que quien se segun ser si sin sobre son su sus un una "
    "uno unos y ya".split()
)

Codificador = Callable[[list[str]], np.ndarray]


@dataclass(frozen=True)
class Resultado:
    """Fragmento recuperado y su similitud (coseno) con la consulta."""

    fragmento: Fragmento
    similitud: float


def tokenizar(texto: str) -> list[str]:
    """Minúsculas, sin tildes ni palabras vacías."""
    plano = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return [p for p in re.findall(r"[a-z0-9]+", plano) if p not in _VACIAS]


def ventanas(texto: str) -> list[str]:
    """Trozos cortos y solapados de un fragmento."""
    palabras = texto.split()
    ultimo = max(len(palabras) - PALABRAS_VENTANA + PALABRAS_AVANCE, 1)
    return [" ".join(palabras[i : i + PALABRAS_VENTANA]) for i in range(0, ultimo, PALABRAS_AVANCE)]


def codificador_local() -> Codificador:
    """Modelo de embeddings que se ejecuta en el PC (se descarga la primera vez)."""
    from fastembed import TextEmbedding

    modelo = TextEmbedding(MODELO, cache_dir=str(RAIZ / "data" / "modelos"))

    def codificar(textos: list[str]) -> np.ndarray:
        vectores = np.array(list(modelo.embed(textos)), dtype=np.float32)
        return vectores / np.linalg.norm(vectores, axis=1, keepdims=True)

    return codificar


def cargar_fragmentos(ruta: Path = RUTA_FRAGMENTOS) -> list[Fragmento]:
    """Lee el JSONL que genera la ingesta."""
    with ruta.open(encoding="utf-8") as archivo:
        return [Fragmento.model_validate_json(linea) for linea in archivo]


def huella(fragmentos: list[Fragmento]) -> str:
    """Identifica el contenido indexado para detectar un índice desactualizado."""
    resumen = hashlib.sha256(MODELO.encode())
    for f in fragmentos:
        resumen.update(f"{f.id}\0{f.texto}\0".encode())
    return resumen.hexdigest()


def crear_vectores(fragmentos: list[Fragmento], codificar: Codificador):
    """Devuelve los vectores de todas las ventanas y el fragmento de cada una."""
    textos, duenos = [], []
    for i, fragmento in enumerate(fragmentos):
        for ventana in ventanas(fragmento.texto):
            textos.append(ventana)
            duenos.append(i)
    return codificar(textos), np.array(duenos)


class Buscador:
    """Recupera los fragmentos más relevantes para una consulta."""

    def __init__(self, fragmentos, vectores, duenos, codificar: Codificador):
        self.fragmentos = fragmentos
        self.vectores = vectores
        self.duenos = duenos
        self.codificar = codificar
        self.bm25 = BM25Okapi([tokenizar(f.texto) for f in fragmentos])

    def buscar(self, consulta: str, k: int = 5, modo: str = "hibrida") -> list[Resultado]:
        """Los `k` mejores fragmentos según `modo`: "hibrida", "vectores" o "bm25"."""
        if modo not in ("hibrida", "vectores", "bm25"):
            raise ValueError(f"Modo de búsqueda desconocido: {modo}")
        puntajes = self.vectores @ self.codificar([consulta])[0]
        similitud = np.full(len(self.fragmentos), -1.0)
        np.maximum.at(similitud, self.duenos, puntajes)

        listas = [] if modo == "bm25" else [np.argsort(-similitud)[:CANDIDATOS]]
        if modo != "vectores":
            palabras = self.bm25.get_scores(tokenizar(consulta))
            listas.append([i for i in np.argsort(-palabras)[:CANDIDATOS] if palabras[i] > 0])

        # Fusión por posición recíproca: no mezcla escalas distintas de puntaje.
        fusion: dict[int, float] = {}
        for lista in listas:
            for posicion, i in enumerate(lista):
                fusion[int(i)] = fusion.get(int(i), 0.0) + 1 / (K_FUSION + posicion + 1)
        mejores = sorted(fusion, key=fusion.get, reverse=True)[:k]
        return [Resultado(self.fragmentos[i], float(similitud[i])) for i in mejores]


def indexar() -> int:
    """Calcula y guarda los vectores; devuelve cuántas ventanas se indexaron."""
    fragmentos = cargar_fragmentos()
    vectores, duenos = crear_vectores(fragmentos, codificador_local())
    np.savez_compressed(RUTA_VECTORES, vectores=vectores, duenos=duenos, huella=huella(fragmentos))
    return len(duenos)


def cargar_buscador() -> Buscador:
    """Abre el índice guardado y comprueba que corresponda a los fragmentos actuales."""
    fragmentos = cargar_fragmentos()
    with np.load(RUTA_VECTORES) as datos:
        if str(datos["huella"]) != huella(fragmentos):
            raise ValueError("Índice desactualizado: ejecuta python -m src.busqueda")
        vectores, duenos = datos["vectores"], datos["duenos"]
    return Buscador(fragmentos, vectores, duenos, codificador_local())


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(f"Listo: {indexar()} ventanas indexadas")
    else:
        for r in cargar_buscador().buscar(" ".join(sys.argv[1:])):
            f = r.fragmento
            origen = f"cap. {f.capitulo}" if f.capitulo else f"p. {f.pagina}"
            print(f"{r.similitud:.3f} [{f.libro}, {origen}] {f.texto[:120]}")
