from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.evaluation.benchmark import answer_with_provider, build_prompt
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.models.ollama import DEFAULT_OLLAMA_BASE_URL, DEFAULT_OLLAMA_MODEL
from gspgemma.projection.pipeline import build_task_projection
from gspgemma.reports import utc_now
from gspgemma.retrieval.sqlite_store import (
    build_sqlite_store,
    retrieve_evidence_sqlite,
    retrieve_reasoning_packet,
)

EXACT_RUNTIME_CONTRACTS = {
    "evidence_bundle": "evidence.bundle",
    "candidate_bundle": "candidate.bundle",
    "compilation_bundle": "compilation.bundle",
    "validation_report": "validation.report",
    "uncertainty_map": "uncertainty.map",
    "task_projection_bundle": "task.projection.bundle",
}


@dataclass(frozen=True)
class CompilationResult:
    evidence_bundle: dict[str, Any]
    candidate_bundle: dict[str, Any]
    compilation_bundle: dict[str, Any]
    validation_report: dict[str, Any]
    uncertainty_map: dict[str, Any]
    task_projection_bundle: dict[str, Any]
    validation: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class GSPRunResult:
    query: str
    provider: str
    model: str
    prompt: str
    answer: dict[str, Any]
    compilation: CompilationResult
    reasoning_packet: dict[str, Any]
    report_path: Path

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "gspgemma.run.v1",
            "generated_at": utc_now(),
            "query": self.query,
            "provider": self.provider,
            "model": self.model,
            "prompt": self.prompt,
            "answer": self.answer,
            "reasoning_packet": self.reasoning_packet,
            "artifacts": self.compilation.as_dict(),
        }


class GSPCompiler:
    """Stable post-RAG API that emits exact upstream GSP artifacts."""

    def __init__(self, *, schema_root: Path | str | None = None) -> None:
        self.catalog = load_schema_catalog(schema_root) if schema_root else load_schema_catalog()
        self.registry = build_schema_registry(self.catalog)

    def compile_bundle(
        self,
        *,
        query: str,
        evidence_bundle: dict[str, Any],
        category: str | None = None,
        reasoning_packet: dict[str, Any] | None = None,
        projection_card_target: int | None = None,
    ) -> CompilationResult:
        self._validate("evidence.bundle", evidence_bundle)
        compiled = compile_evidence(evidence_bundle)
        projection = build_task_projection(
            compiled["compilation_bundle"],
            query=query,
            category=category,
            projection_card_target=projection_card_target,
            reasoning_packet=reasoning_packet,
        )
        artifacts = {
            "evidence_bundle": evidence_bundle,
            **compiled,
            "task_projection_bundle": projection,
        }
        checked = []
        for artifact_name, contract_name in EXACT_RUNTIME_CONTRACTS.items():
            self._validate(contract_name, artifacts[artifact_name])
            checked.append(contract_name)
        return CompilationResult(
            evidence_bundle=evidence_bundle,
            candidate_bundle=compiled["candidate_bundle"],
            compilation_bundle=compiled["compilation_bundle"],
            validation_report=compiled["validation_report"],
            uncertainty_map=compiled["uncertainty_map"],
            task_projection_bundle=projection,
            validation={
                "status": "pass",
                "authority": str(self.catalog.schema_root),
                "contracts_checked": checked,
            },
        )

    def run_corpus(
        self,
        *,
        query: str,
        corpus_dir: Path | str,
        output_dir: Path | str,
        provider: str = "mock",
        model: str = DEFAULT_OLLAMA_MODEL,
        base_url: str = DEFAULT_OLLAMA_BASE_URL,
        temperature: float = 0.0,
        timeout: float = 120.0,
        think: str = "off",
        top_k: int = 8,
        category: str | None = None,
    ) -> GSPRunResult:
        if provider not in {"mock", "ollama"}:
            raise ValueError("provider must be mock or ollama")
        target = Path(output_dir).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        index = build_corpus_index(corpus_dir)
        db_path = target / "corpus.sqlite"
        build_sqlite_store(index, db_path)
        evidence = retrieve_evidence_sqlite(query, db_path=db_path, top_k=top_k)
        reasoning_packet = retrieve_reasoning_packet(
            query,
            db_path=db_path,
            evidence_bundle=evidence,
        )
        compilation = self.compile_bundle(
            query=query,
            evidence_bundle=evidence,
            category=category,
            reasoning_packet=reasoning_packet,
        )
        prompt = build_prompt(
            mode="compiled",
            query=query,
            evidence_bundle=evidence,
            projection_bundle=compilation.task_projection_bundle,
            compiled_prompt_style="reasoning",
        )
        answer = answer_with_provider(
            provider=provider,
            mode="compiled",
            query=query,
            evidence_bundle=evidence,
            projection_bundle=compilation.task_projection_bundle,
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
            compiled_prompt_style="reasoning",
        )
        result = GSPRunResult(
            query=query,
            provider=provider,
            model=model if provider == "ollama" else "mock",
            prompt=prompt,
            answer=answer,
            compilation=compilation,
            reasoning_packet=reasoning_packet,
            report_path=target / "gsp_run.json",
        )
        result.report_path.write_text(
            json.dumps(result.as_dict(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return result

    def _validate(self, contract_name: str, payload: dict[str, Any]) -> None:
        validate_instance(payload, self.catalog.schema(contract_name), self.registry)

