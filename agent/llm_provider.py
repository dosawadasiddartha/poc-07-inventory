"""Select the chat model (Gemini or a local Ollama server) from configuration."""

import os
from typing import Any

from dotenv import load_dotenv

load_dotenv()

GEMINI_MODEL = "gemini-3.5-flash-lite"
OLLAMA_DEFAULT_URL = "http://localhost:11434"
OLLAMA_DEFAULT_MODEL = "llama3.2:3b"
PROVIDERS = ("Gemini", "Ollama")


def configured_provider() -> str:
    """Return the provider selected by LLM_PROVIDER (defaults to Gemini)."""
    return "Ollama" if os.getenv("LLM_PROVIDER", "gemini").strip().lower() == "ollama" else "Gemini"


def configured_ollama_url() -> str:
    return os.getenv("OLLAMA_BASE_URL", OLLAMA_DEFAULT_URL).rstrip("/")


def configured_ollama_model() -> str:
    return os.getenv("OLLAMA_MODEL", OLLAMA_DEFAULT_MODEL)


def get_chat_model(
    provider: str | None = None,
    *,
    ollama_model: str | None = None,
    ollama_base_url: str | None = None,
) -> Any:
    """Build a LangChain chat model for the requested provider."""
    provider = provider or configured_provider()
    if provider not in PROVIDERS:
        raise ValueError(f"provider must be one of {PROVIDERS}")

    if provider == "Ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=ollama_model or configured_ollama_model(),
            base_url=ollama_base_url or configured_ollama_url(),
            temperature=0,
        )

    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("GOOGLE_API_KEY is required to use the Gemini provider.")
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(model=GEMINI_MODEL, temperature=0, transport="rest")
