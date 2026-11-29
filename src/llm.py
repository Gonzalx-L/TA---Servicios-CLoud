"""Llamadas a Claude con salida estructurada y medición de uso."""

import time
from typing import TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

from src.config import RAIZ

T = TypeVar("T", bound=BaseModel)

# USD por millón de tokens (entrada, salida). Verificar en la página de precios de Anthropic.
PRECIOS = {"claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}


class NoDisponible(Exception):
    """La función pedida no está implementada o falta o falló un servicio."""


class Claude:
    """Cliente que acumula tokens, costo y tiempo de las llamadas de una consulta."""

    def __init__(self, cliente: anthropic.Anthropic, modelo: str):
        self.cliente = cliente
        self.modelo = modelo
        self.tokens_prompt = 0
        self.tokens_respuesta = 0
        self.costo_usd: float | None = 0.0
        self.latencia_ms = 0

    def consultar(self, prompt: str, mensaje: str, salida: type[T]) -> T:
        """Usa `prompts/<prompt>.md` como sistema. Si Claude declina, la API prueba otro modelo."""
        sistema = (RAIZ / "prompts" / f"{prompt}.md").read_text(encoding="utf-8")
        inicio = time.perf_counter()
        try:
            respuesta = self.cliente.beta.messages.parse(
                model=self.modelo,
                max_tokens=8000,
                system=sistema,
                messages=[{"role": "user", "content": mensaje}],
                output_format=salida,
                output_config={"effort": "low"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except (anthropic.APIError, ValidationError) as error:
            raise NoDisponible(type(error).__name__) from error
        finally:
            self.latencia_ms += int((time.perf_counter() - inicio) * 1000)
        self._contar(respuesta.model, respuesta.usage)
        if respuesta.stop_reason != "end_turn" or respuesta.parsed_output is None:
            raise NoDisponible(f"Respuesta incompleta: {respuesta.stop_reason}")
        return respuesta.parsed_output

    def _contar(self, modelo: str, uso) -> None:
        self.tokens_prompt += uso.input_tokens
        self.tokens_respuesta += uso.output_tokens
        precio = PRECIOS.get(modelo)
        if precio is None or self.costo_usd is None:
            self.costo_usd = None  # Sin precio conocido no se inventa un costo.
        else:
            entrada, salida = precio
            self.costo_usd += (uso.input_tokens * entrada + uso.output_tokens * salida) / 1e6
