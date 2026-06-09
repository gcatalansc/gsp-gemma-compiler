from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "gemma2:2b"


class OllamaConnectionError(RuntimeError):
    """Raised when the local Ollama server cannot satisfy a request."""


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


def parse_json_answer(raw_text: str, *, mode: str, query: str) -> dict[str, Any]:
    try:
        parsed = json.loads(repair_json_text(raw_text))
        if not isinstance(parsed, dict):
            raise ValueError("model JSON root must be an object")
        answer = parsed.get("answer", "")
        citations = parsed.get("citations", [])
        if not isinstance(answer, str):
            answer = str(answer)
        if not isinstance(citations, list):
            citations = []
        citations = [str(citation) for citation in citations]
        unsupported_claims = parsed.get("unsupported_claims", [])
        if not isinstance(unsupported_claims, list):
            unsupported_claims = []
        unsupported_claims = [str(claim) for claim in unsupported_claims]
        parse_status = "valid_json"
    except Exception:  # noqa: BLE001 - invalid model output must degrade into a reportable answer
        answer = raw_text.strip()
        citations = []
        unsupported_claims = []
        parse_status = "invalid_json"

    return {
        "mode": mode,
        "provider": "ollama",
        "query": query,
        "answer": answer,
        "citations": citations,
        "unsupported_claims": unsupported_claims,
        "parse_status": parse_status,
    }


class OllamaProvider:
    def __init__(
        self,
        *,
        model: str = DEFAULT_OLLAMA_MODEL,
        base_url: str = DEFAULT_OLLAMA_BASE_URL,
        temperature: float = 0.0,
        timeout: float = 120.0,
        client: Any | None = None,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.timeout = timeout
        self.client = client or httpx.Client(timeout=timeout)

    def generate(self, *, mode: str, query: str, prompt: str) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": self.temperature,
            },
        }
        started = time.perf_counter()
        try:
            response = self.client.post(f"{self.base_url}/api/generate", json=payload)
            response.raise_for_status()
            raw_response = response.json()
        except Exception as exc:  # noqa: BLE001 - caller needs a uniform CLI-facing failure
            raise OllamaConnectionError(str(exc)) from exc

        latency_ms = round((time.perf_counter() - started) * 1000, 3)
        raw_text = str(raw_response.get("response", ""))
        parsed = parse_json_answer(raw_text, mode=mode, query=query)
        parsed.update(
            {
                "model": self.model,
                "latency_ms": latency_ms,
                "prompt_eval_count": raw_response.get("prompt_eval_count"),
                "eval_count": raw_response.get("eval_count"),
                "raw_provider_response": raw_response,
            }
        )
        return parsed
