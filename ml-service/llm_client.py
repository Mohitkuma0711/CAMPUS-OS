import json
import logging
import os
import sys
import time
from typing import Any

import requests

from api_llm_client import APIUnavailableError
from api_llm_client import generate as generate_api
from cache.llm_cache import get_cached, set_cached, get_task_ttl
from gemini_client import generate as generate_gemini

LOGGER = logging.getLogger(__name__)
OLLAMA_DEFAULT_HOST = "http://localhost:11434"
JSON_MODEL = "qwen2.5:7b"
TEXT_MODEL = "llama3.1:8b"


def _log_event(event_type, **extra):
    """Emit a structured JSONL log line for observability."""
    record = {"ts": time.time(), "type": event_type, **extra}
    print(json.dumps(record), file=sys.stderr, flush=True)


class LocalLLMUnavailableError(RuntimeError):
    """Raised when Ollama cannot be reached or cannot serve a local request."""


def _ollama_host():
    return os.getenv("OLLAMA_HOST", OLLAMA_DEFAULT_HOST).rstrip("/")


def _default_model(response_format):
    configured = os.getenv("OLLAMA_MODEL_DEFAULT")
    if configured:
        return configured
    return JSON_MODEL if response_format == "json" else TEXT_MODEL


def _is_api_provider(provider):
    return (provider or os.getenv("LLM_PROVIDER", "gemini")).lower() == "api"


def _parse_json(content):
    try:
        return json.loads(content)
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError("Local LLM returned invalid JSON") from error


def _generate_local(prompt, response_format, model):
    payload = {"model": model, "prompt": prompt, "stream": False}
    if response_format == "json":
        payload["format"] = "json"

    last_error = None
    for attempt in range(2 if response_format == "json" else 1):
        try:
            response = requests.post(f"{_ollama_host()}/api/generate", json=payload, timeout=30)
            response.raise_for_status()
            content = response.json()["response"]
            if response_format == "json":
                try:
                    return _parse_json(content)
                except ValueError as error:
                    last_error = error
                    payload["prompt"] = f"Return only valid JSON. Retry this request:\n{prompt}"
                    continue
            return content
        except requests.RequestException as error:
            raise LocalLLMUnavailableError(
                f"Ollama is unavailable at {_ollama_host()}: {error}"
            ) from error
        except (KeyError, TypeError, ValueError) as error:
            last_error = error

    raise ValueError(f"Local LLM returned invalid JSON after 2 attempts: {last_error}")


def generate(
    prompt,
    response_format="text",
    model=None,
    provider=None,
    task=None,
    prompt_version="v1",
    force_refresh=False,
    ttl_seconds=None,
):
    """Generate through Ollama or the configured API using one stable interface.

    ``provider='api'`` is an explicit per-call override. Otherwise LLM_PROVIDER
    selects the provider, and FALLBACK_TO_API controls local failure recovery.

    When ``task`` and ``prompt_version`` are supplied, responses are cached in
    SQLite keyed by SHA-256(prompt_version:model:prompt).  Pass
    ``force_refresh=True`` to bypass the cache explicitly.
    """
    selected_provider = (provider or os.getenv("LLM_PROVIDER", "gemini")).lower()
    selected_model = model or os.getenv("GEMINI_MODEL", "gemini-2.0-flash") if selected_provider == "gemini" else model or _default_model(response_format)

    # --- cache lookup ---
    use_cache = task is not None and not force_refresh
    if use_cache:
        cached = get_cached(prompt, selected_model, prompt_version, ttl_seconds, task)
        if cached is not None:
            _log_event("llm_cache_hit", task=task, model=selected_model, prompt_version=prompt_version)
            if response_format == "json":
                try:
                    return json.loads(cached)
                except (TypeError, json.JSONDecodeError):
                    pass
            return cached
        _log_event("llm_cache_miss", task=task, model=selected_model, prompt_version=prompt_version)

    # --- call LLM ---
    if selected_provider == "gemini":
        result = generate_gemini(prompt, response_format=response_format, model=model)
    elif selected_provider == "api":
        result = generate_api(prompt, response_format=response_format, model=model)
    elif selected_provider == "local":
        try:
            result = _generate_local(prompt, response_format, selected_model)
        except LocalLLMUnavailableError:
            if os.getenv("FALLBACK_TO_API", "false").lower() == "true":
                LOGGER.warning("Ollama unavailable; falling back to the configured API LLM")
                result = generate_api(prompt, response_format=response_format, model=model)
            else:
                raise
    else:
        raise ValueError("LLM_PROVIDER must be 'local', 'gemini', or 'api'")

    # --- cache store ---
    if use_cache:
        set_cached(prompt, selected_model, result, prompt_version, task)

    return result


def check_local_llm():
    """Log Ollama reachability and required model availability at startup."""
    try:
        response = requests.get(f"{_ollama_host()}/api/tags", timeout=5)
        response.raise_for_status()
        models = {item.get("name") for item in response.json().get("models", [])}
        required = {JSON_MODEL, TEXT_MODEL}
        missing = sorted(required - models)
        if missing:
            for model in missing:
                LOGGER.error("Model %s not found - run `ollama pull %s`", model, model)
            return False
        LOGGER.info("Ollama reachable at %s; models pulled: %s", _ollama_host(), ", ".join(sorted(models)))
        return True
    except (requests.RequestException, KeyError, TypeError, ValueError) as error:
        LOGGER.warning("Ollama is not reachable at %s: %s", _ollama_host(), error)
        return False
