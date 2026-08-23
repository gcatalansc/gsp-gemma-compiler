from __future__ import annotations

from typing import Any

import pytest

from gspgemma.models.ollama import (
    DEFAULT_GEMMA4_E2B_DIGEST,
    OllamaConnectionError,
    OllamaProvider,
    get_model_digest,
    parse_json_answer,
    resolve_thinking_enabled,
)


def test_parse_json_answer_accepts_model_json() -> None:
    parsed = parse_json_answer(
        '{"answer":"Contracts must pass.","citations":["evidence-1"]}',
        mode="compiled",
        query="What must pass?",
    )

    assert parsed["parse_status"] == "valid_json"
    assert parsed["answer"] == "Contracts must pass."
    assert parsed["citations"] == ["evidence-1"]


def test_parse_json_answer_joins_answer_lists() -> None:
    parsed = parse_json_answer(
        '{"answer":["First supported sentence.","Second supported sentence."],"citations":["e1"]}',
        mode="compiled",
        query="Q?",
    )

    assert parsed["parse_status"] == "valid_json"
    assert parsed["answer"] == "First supported sentence. Second supported sentence."
    assert parsed["citations"] == ["e1"]


def test_parse_json_answer_accepts_fenced_json() -> None:
    parsed = parse_json_answer(
        '```json\n{"answer":"ok","citations":[]}\n```',
        mode="raw",
        query="Q?",
    )

    assert parsed["parse_status"] == "valid_json"
    assert parsed["answer"] == "ok"


def test_parse_json_answer_repairs_trailing_commas() -> None:
    parsed = parse_json_answer(
        '```json\n{"answer":"ok","citations":["e1",]}\n```',
        mode="rag",
        query="Q?",
    )

    assert parsed["parse_status"] == "valid_json"
    assert parsed["citations"] == ["e1"]


def test_parse_json_answer_extracts_json_object_from_prose() -> None:
    parsed = parse_json_answer(
        'Here is the answer: {"answer":"ok","citations":["e1"],"unsupported_claims":[]}',
        mode="compiled",
        query="Q?",
    )

    assert parsed["parse_status"] == "valid_json"
    assert parsed["citations"] == ["e1"]
    assert parsed["unsupported_claims"] == []


def test_parse_json_answer_degrades_invalid_json() -> None:
    parsed = parse_json_answer("Contracts must pass.", mode="rag", query="What must pass?")

    assert parsed["parse_status"] == "invalid_json"
    assert parsed["answer"] == "Contracts must pass."
    assert parsed["citations"] == []


def test_parse_compiled_text_answer_extracts_inline_citations() -> None:
    parsed = parse_json_answer(
        "- documents: `documents` table [e-doc]\n"
        "- chunks: `chunks` table [e-chunks]\n"
        "- sparse retrieval text: `chunks_fts` virtual table [e-fts]",
        mode="compiled",
        query="Which SQLite tables hold documents, chunks, and sparse retrieval text?",
    )

    assert parsed["parse_status"] == "structured_text"
    assert parsed["structured_output_validity"] == 1.0
    assert parsed["citations"] == ["e-doc", "e-chunks", "e-fts"]
    assert "`chunks_fts` virtual table" in parsed["answer"]


def test_ollama_provider_builds_generate_payload_and_parses_response() -> None:
    calls: list[dict[str, Any]] = []

    class FakeClient:
        def post(self, url: str, json: dict[str, Any]) -> Any:
            calls.append({"url": url, "json": json})

            class Response:
                def raise_for_status(self) -> None:
                    return None

                def json(self) -> dict[str, Any]:
                    return {
                        "response": '{"answer":"ok","citations":["e1"]}',
                        "prompt_eval_count": 12,
                        "eval_count": 4,
                    }

            return Response()

    provider = OllamaProvider(
        model="gemma2:2b",
        base_url="http://localhost:11434",
        client=FakeClient(),
    )

    answer = provider.generate(mode="compiled", query="Q?", prompt="Prompt body")

    assert calls[0]["url"] == "http://localhost:11434/api/generate"
    payload = calls[0]["json"]
    assert payload["model"] == "gemma2:2b"
    assert payload["stream"] is False
    assert "format" not in payload
    assert payload["options"]["temperature"] == 0.0
    assert "Prompt body" in payload["prompt"]
    assert answer["provider"] == "ollama"
    assert answer["model"] == "gemma2:2b"
    assert answer["answer"] == "ok"
    assert answer["citations"] == ["e1"]
    assert answer["prompt_eval_count"] == 12
    assert answer["eval_count"] == 4


def test_ollama_provider_sends_thinking_payload_and_preserves_trace() -> None:
    calls: list[dict[str, Any]] = []

    class FakeClient:
        def post(self, url: str, json: dict[str, Any]) -> Any:
            calls.append({"url": url, "json": json})

            class Response:
                def raise_for_status(self) -> None:
                    return None

                def json(self) -> dict[str, Any]:
                    return {
                        "thinking": "Reason over the compiled claim cards.",
                        "response": '{"answer":"ok","citations":["e1"]}',
                    }

            return Response()

    provider = OllamaProvider(model="gemma4:e2b", think="on", client=FakeClient())
    answer = provider.generate(mode="compiled", query="Q?", prompt="Prompt body")

    payload = calls[0]["json"]
    assert payload["think"] is True
    assert payload["prompt"].startswith("<|think|>")
    assert answer["thinking_enabled"] is True
    assert answer["thinking"] == "Reason over the compiled claim cards."
    assert answer["thinking_tokens_estimate"] > 0
    assert answer["answer"] == "ok"


def test_ollama_provider_accepts_json_schema_format() -> None:
    calls: list[dict[str, Any]] = []

    class FakeClient:
        def post(self, url: str, json: dict[str, Any]) -> Any:
            calls.append({"url": url, "json": json})

            class Response:
                def raise_for_status(self) -> None:
                    return None

                def json(self) -> dict[str, Any]:
                    return {"response": '{"answer":"ok"}'}

            return Response()

    schema = {
        "type": "object",
        "properties": {"answer": {"type": "string"}},
        "required": ["answer"],
    }
    provider = OllamaProvider(model="gemma4:e2b", client=FakeClient())
    provider.generate(
        mode="agent-gsp",
        query="Q?",
        prompt="Prompt body",
        response_schema=schema,
    )

    assert calls[0]["json"]["format"] == schema


def test_thinking_auto_only_enables_known_thinking_models() -> None:
    assert resolve_thinking_enabled("gemma4:e2b", "auto") is True
    assert resolve_thinking_enabled("gemma2:2b", "auto") is False


def test_get_model_digest_reads_exact_installed_ollama_identity() -> None:
    class FakeClient:
        def get(self, url: str) -> Any:
            assert url == "http://127.0.0.1:11434/api/tags"

            class Response:
                def raise_for_status(self) -> None:
                    return None

                def json(self) -> dict[str, Any]:
                    return {
                        "models": [
                            {
                                "name": "gemma4:e2b",
                                "digest": DEFAULT_GEMMA4_E2B_DIGEST,
                            }
                        ]
                    }

            return Response()

    assert get_model_digest(
        "gemma4:e2b",
        base_url="http://127.0.0.1:11434",
        client=FakeClient(),
    ) == DEFAULT_GEMMA4_E2B_DIGEST


def test_ollama_provider_raises_connection_error() -> None:
    class FailingClient:
        def post(self, url: str, json: dict[str, Any]) -> Any:
            raise RuntimeError("connection refused")

    provider = OllamaProvider(model="gemma2:2b", client=FailingClient())

    with pytest.raises(OllamaConnectionError):
        provider.generate(mode="raw", query="Q?", prompt="Prompt body")
