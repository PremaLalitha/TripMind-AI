"""Ollama and ChatOllama integration layer for local Llama execution."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

from backend.ai.prompts import TRAVEL_SYSTEM_PROMPT
from backend.config import Settings, get_settings


class OllamaServiceError(Exception):
    """Raised when the local Ollama server is unreachable or returns an error."""


def _normalize_model_name(name: str) -> str:
    """Strip `:latest` tag for comparison while preserving specific tags."""
    return name[:-7] if name.endswith(":latest") else name


def check_ollama_status(settings: Settings | None = None) -> dict[str, Any]:
    """Query Ollama `/api/tags` to verify server reachability and model availability."""
    cfg = settings or get_settings()
    base_url = cfg.ollama_base_url.rstrip("/")
    configured = cfg.ollama_model

    try:
        with httpx.Client(timeout=5.0) as client:
            response = client.get(f"{base_url}/api/tags")
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPError as exc:
        return {
            "reachable": False,
            "base_url": base_url,
            "configured_model": configured,
            "model_available": False,
            "available_models": [],
            "error": f"Could not connect to Ollama at {base_url}: {exc}",
        }

    models = [m.get("name", "") for m in payload.get("models", []) if m.get("name")]
    target_norm = _normalize_model_name(configured)
    model_available = any(
        m == configured or _normalize_model_name(m) == target_norm for m in models
    )

    return {
        "reachable": True,
        "base_url": base_url,
        "configured_model": configured,
        "model_available": model_available,
        "available_models": models,
        "error": None if model_available else f"Model '{configured}' is not pulled in Ollama.",
    }


def get_chat_model(
    settings: Settings | None = None,
    temperature: float = 0.3,
    json_mode: bool = False,
) -> ChatOllama:
    """Create a configured ChatOllama instance pointing to the local Llama model."""
    cfg = settings or get_settings()
    kwargs: dict[str, Any] = {
        "model": cfg.ollama_model,
        "base_url": cfg.ollama_base_url.rstrip("/"),
        "temperature": temperature,
        "keep_alive": "10m",
    }
    if json_mode:
        kwargs["format"] = "json"
    return ChatOllama(**kwargs)


def _to_langchain_messages(
    messages: list[dict[str, str]],
    system_prompt: str,
) -> list[BaseMessage]:
    """Convert `{role, content}` dicts into LangChain message objects."""
    lc_messages: list[BaseMessage] = [SystemMessage(content=system_prompt)]
    for msg in messages:
        role = msg.get("role", "user").lower()
        content = msg.get("content", "")
        if role == "assistant":
            lc_messages.append(AIMessage(content=content))
        elif role == "system":
            lc_messages.append(SystemMessage(content=content))
        else:
            lc_messages.append(HumanMessage(content=content))
    return lc_messages


def generate_travel_reply(
    messages: list[dict[str, str]],
    system_prompt: str = TRAVEL_SYSTEM_PROMPT,
    settings: Settings | None = None,
    temperature: float = 0.3,
    json_mode: bool = False,
) -> dict[str, str]:
    """Invoke local Llama via ChatOllama and return the generated text and model name."""
    cfg = settings or get_settings()
    chat_model = get_chat_model(settings=cfg, temperature=temperature, json_mode=json_mode)
    lc_messages = _to_langchain_messages(messages, system_prompt)

    try:
        result = chat_model.invoke(lc_messages)
    except Exception as exc:
        raise OllamaServiceError(
            f"Ollama failed while generating a response with model '{cfg.ollama_model}': {exc}"
        ) from exc

    content = result.content if isinstance(result.content, str) else str(result.content)
    return {
        "content": content.strip(),
        "model": cfg.ollama_model,
    }


def extract_json_object(raw_text: str) -> dict[str, Any] | None:
    """Safely parse a JSON object from an LLM response (including fenced ```json blocks)."""
    text = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    else:
        brace_match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if brace_match:
            text = brace_match.group(0)

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None
