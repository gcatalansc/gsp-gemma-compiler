from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "gemma4:e2b"
DEFAULT_GEMMA4_E2B_DIGEST = (
    "7fbdbf8f5e45a75bb122155ed546e765b4d9c53a1285f62fd9f506baa1c5a47e"
)
DEFAULT_OLLAMA_MATRIX_MODELS = ["gemma4:e2b", "gemma4:e4b"]
THINKING_MODES = {"off", "on", "auto"}


class OllamaConnectionError(RuntimeError):
    """Raised when the local Ollama server cannot satisfy a request."""


def validate_thinking_mode(mode: str) -> str:
    if mode not in THINKING_MODES:
        raise ValueError("think must be off, on, or auto.")
    return mode


def model_supports_thinking(model: str) -> bool:
    normalized = model.casefold()
    return normalized.startswith("gemma4") or normalized.startswith("qwen3")


def resolve_thinking_enabled(model: str, think: str) -> bool:
    mode = validate_thinking_mode(think)
    if mode == "on":
        return True
    if mode == "auto":
        return model_supports_thinking(model)
    return False


def thinking_prompt(prompt: str, *, model: str, thinking_enabled: bool) -> str:
    if thinking_enabled and model.casefold().startswith("gemma4"):
        return f"<|think|>\n{prompt}"
    return prompt


def estimate_tokens(text: str) -> int:
    return max(0, len(text.split()))


def list_available_models(
    *,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    timeout: float = 10.0,
    client: Any | None = None,
) -> set[str]:
    http_client = client or httpx.Client(timeout=timeout)
    try:
        response = http_client.get(f"{base_url.rstrip('/')}/api/tags")
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:  # noqa: BLE001 - uniform caller-facing provider error
        raise OllamaConnectionError(str(exc)) from exc
    return {
        str(item.get("name") or item.get("model"))
        for item in payload.get("models", [])
        if item.get("name") or item.get("model")
    }


def get_model_digest(
    model: str,
    *,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    timeout: float = 10.0,
    client: Any | None = None,
) -> str:
    http_client = client or httpx.Client(timeout=timeout)
    try:
        response = http_client.get(f"{base_url.rstrip('/')}/api/tags")
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:  # noqa: BLE001 - uniform caller-facing provider error
        raise OllamaConnectionError(str(exc)) from exc
    for item in payload.get("models", []):
        installed_name = str(item.get("name") or item.get("model") or "")
        if installed_name == model:
            digest = str(item.get("digest") or "")
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise OllamaConnectionError(
                    f"Ollama model {model} does not expose a valid SHA256 digest."
                )
            return digest
    raise OllamaConnectionError(f"Ollama model is not installed: {model}")


def strip_json_fence(raw_text: str) -> str:
    text = raw_text.strip()
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else text


def extract_json_object(raw_text: str) -> str:
    text = strip_json_fence(raw_text)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def repair_json_text(raw_text: str) -> str:
    return re.sub(r",\s*([}\]])", r"\1", extract_json_object(raw_text))


def inline_citations(raw_text: str) -> list[str]:
    citations = []
    for match in re.findall(r"\[([A-Za-z0-9][A-Za-z0-9_.:-]{1,120})\]", raw_text):
        if match not in citations:
            citations.append(match)
    return citations


def partial_json_answer(raw_text: str) -> str:
    match = re.search(
        r'"answer"\s*:\s*"(?P<answer>.*?)(?:",\s*"citations"|"\s*[,}])',
        raw_text,
        flags=re.DOTALL,
    )
    if not match:
        return raw_text.strip()
    return match.group("answer").replace('\\"', '"').strip()


def parse_json_answer(raw_text: str, *, mode: str, query: str) -> dict[str, Any]:
    try:
        parsed = json.loads(repair_json_text(raw_text))
        if not isinstance(parsed, dict):
            raise ValueError("model JSON root must be an object")
        answer = parsed.get("answer", "")
        citations = parsed.get("citations", [])
        if isinstance(answer, list):
            answer = " ".join(str(item).strip() for item in answer if str(item).strip())
        elif not isinstance(answer, str):
            answer = str(answer)
        if not isinstance(citations, list):
            citations = []
        citations = [str(citation) for citation in citations]
        unsupported_claims = parsed.get("unsupported_claims", [])
        if not isinstance(unsupported_claims, list):
            unsupported_claims = []
        unsupported_claims = [str(claim) for claim in unsupported_claims]
        parse_status = "valid_json"
        structured_output_validity = 1.0
    except Exception:  # noqa: BLE001 - invalid model output must degrade into a reportable answer
        answer = partial_json_answer(raw_text) if mode == "compiled" else raw_text.strip()
        citations = inline_citations(answer) if mode == "compiled" else []
        unsupported_claims = []
        parse_status = "structured_text" if mode == "compiled" and answer else "invalid_json"
        structured_output_validity = 1.0 if mode == "compiled" and answer else 0.0

    return {
        "mode": mode,
        "provider": "ollama",
        "query": query,
        "answer": answer,
        "citations": citations,
        "unsupported_claims": unsupported_claims,
        "parse_status": parse_status,
        "structured_output_validity": structured_output_validity,
    }


class OllamaProvider:
    def __init__(
        self,
        *,
        model: str = DEFAULT_OLLAMA_MODEL,
        base_url: str = DEFAULT_OLLAMA_BASE_URL,
        temperature: float = 0.0,
        timeout: float = 120.0,
        think: str = "off",
        client: Any | None = None,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.timeout = timeout
        self.think = validate_thinking_mode(think)
        self.client = client or httpx.Client(timeout=timeout)

    def generate(
        self,
        *,
        mode: str,
        query: str,
        prompt: str,
        response_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        thinking_enabled = resolve_thinking_enabled(self.model, self.think)
        final_prompt = thinking_prompt(
            prompt,
            model=self.model,
            thinking_enabled=thinking_enabled,
        )
        payload = {
            "model": self.model,
            "prompt": final_prompt,
            "stream": False,
            "think": thinking_enabled,
            "options": {
                "temperature": self.temperature,
            },
        }
        if response_schema is not None:
            payload["format"] = response_schema
        elif mode != "compiled":
            payload["format"] = "json"
        started = time.perf_counter()
        try:
            response = self.client.post(f"{self.base_url}/api/generate", json=payload)
            response.raise_for_status()
            raw_response = response.json()
        except Exception as exc:  # noqa: BLE001 - caller needs a uniform CLI-facing failure
            raise OllamaConnectionError(str(exc)) from exc

        latency_ms = round((time.perf_counter() - started) * 1000, 3)
        raw_text = str(raw_response.get("response", ""))
        thinking = str(raw_response.get("thinking", "") or "")
        parsed = parse_json_answer(raw_text, mode=mode, query=query)
        parsed.update(
            {
                "model": self.model,
                "prompt_sent_to_provider": final_prompt,
                "thinking_enabled": thinking_enabled,
                "thinking": thinking,
                "thinking_tokens_estimate": estimate_tokens(thinking),
                "latency_ms": latency_ms,
                "thinking_latency_ms": latency_ms if thinking else 0.0,
                "prompt_eval_count": raw_response.get("prompt_eval_count"),
                "eval_count": raw_response.get("eval_count"),
                "raw_provider_response": raw_response,
            }
        )
        return parsed
