from __future__ import annotations

from typing import Any

from .config import Settings
from .net import use_system_certificates


def chat_model(settings: Settings) -> Any | None:
    provider = (settings.llm_provider or "none").lower().strip()
    if provider in {"", "none", "rules", "offline"}:
        return None
    use_system_certificates()
    if provider == "azure":
        from langchain_openai import AzureChatOpenAI

        return AzureChatOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version,
            azure_deployment=settings.azure_chat_deployment,
            temperature=0,
        )
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(api_key=settings.openai_api_key, model=settings.openai_chat_model, temperature=0)
    raise ValueError(f"Unknown LLM_PROVIDER '{settings.llm_provider}'")


def model_label(settings: Settings) -> str:
    provider = (settings.llm_provider or "none").lower().strip()
    if provider == "azure":
        return f"azure:{settings.azure_chat_deployment}"
    if provider == "openai":
        return f"openai:{settings.openai_chat_model}"
    return "rules"
