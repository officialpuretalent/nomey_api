"""
LLM factory — single cached ChatGoogleGenerativeAI instance.
Model is always read from config, never hardcoded.
"""

from __future__ import annotations

from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import get_settings


@lru_cache(maxsize=1)
def get_llm(temperature: float = 0.0) -> ChatGoogleGenerativeAI:
    """Return a cached LLM instance. Temperature is baked in at first call."""
    settings = get_settings()
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=temperature,
    )


def get_structured_llm(schema, temperature: float = 0.0):
    """Return an LLM bound to a Pydantic schema for structured output."""
    return get_llm(temperature).with_structured_output(schema)
