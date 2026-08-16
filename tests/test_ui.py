from __future__ import annotations

import json

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.ui import load_ui_data, write_ui_assets

runner = CliRunner()


def seed_reports(root) -> None:
    (root / "benchmark_traces").mkdir(parents=True)
    (root / "metrics.json").write_text(
        json.dumps(
            {
                "provider": "mock",
                "model": "mock",
                "checked_count": 3,
                "metrics": {
                    "raw": {"citation_validity": 0.0},
                    "rag": {"citation_validity": 1.0},
                    "compiled": {"citation_validity": 1.0},
                },
            }
        ),
        encoding="utf-8",
    )
    (root / "corpus_inspection.json").write_text(
        json.dumps(
            {
                "document_count": 1,
                "chunk_count": 1,
                "chunks": [{"chunk_id": "c1", "doc_id": "d1", "text": "stored chunk"}],
            }
        ),
        encoding="utf-8",
    )
    (root / "dataset_robustness_audit.json").write_text(
        json.dumps(
            {
                "implemented_total": 66,
                "exact_distribution_total": 66,
                "status": "pass",
            }
        ),
        encoding="utf-8",
    )
    (root / "topk_sensitivity.json").write_text(
        json.dumps(
            {
                "runs": [
                    {
                        "model": "mock",
                        "top_k": 8,
                        "metrics": {
                            "rag": {"quality_score": 0.7},
                            "compiled": {"quality_score": 0.9},
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    (root / "compiled_ablation.json").write_text(
        json.dumps(
            {
                "metrics": {
                    "compiled_full": {
                        "quality_score": 0.9,
                        "claim_support_rate": 1.0,
                        "unsupported_claim_rate": 0.0,
                    },
                    "compiled_no_answer_units": {
                        "quality_score": 0.4,
                        "claim_support_rate": 0.5,
                        "unsupported_claim_rate": 0.5,
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    (root / "statistical_robustness.json").write_text(
        json.dumps({"combined": {"quality_score": {"mean": 0.2, "ci_low": 0.1, "ci_high": 0.3}}}),
        encoding="utf-8",
    )
    (root / "cross_model_generalization.json").write_text(
        json.dumps(
            {
                "conclusion": "architecture_portable_signal",
                "families_with_compiled_win": ["gemma", "mock"],
            }
        ),
        encoding="utf-8",
    )
    (root / "human_eval_pack.json").write_text(
        json.dumps({"checked_count": 2}),
        encoding="utf-8",
    )
    (root / "semantic_heldout_benchmark.json").write_text(
        json.dumps(
            {
                "status": "pass",
                "paired_count": 20,
                "expected_pairs": 20,
                "paired_metrics": {
                    "quality_content": {
                        "mean": 0.12,
                        "ci_low": 0.04,
                        "ci_high": 0.20,
                    }
                },
                "wins_ties_losses": {"compiled_wins": 14, "ties": 2, "rag_wins": 4},
                "verdict": {"public_claim_ready": True},
            }
        ),
        encoding="utf-8",
    )
    (root / "semantic_repeatability.json").write_text(
        json.dumps(
            {
                "status": "pass",
                "e2b": {
                    "run_count": 3,
                    "question_count": 20,
                    "question_mean_metrics": {
                        "quality_content": {
                            "mean": 0.10,
                            "ci_low": 0.03,
                            "ci_high": 0.17,
                        }
                    },
                },
                "verdict": {"repeatability_gate_pass": True},
            }
        ),
        encoding="utf-8",
    )
    (root / "semantic_router_benchmark.json").write_text(
        json.dumps(
            {
                "status": "pass",
                "paired_metrics": {"quality_content": {"mean": 0.04}},
                "route_summary": {
                    "selected_mode_counts": {"rag": 12, "compiled": 8},
                    "mean_compilation_cost_ms": 42.0,
                },
                "verdict": {
                    "operational_gate_pass": True,
                    "public_router_claim_ready": False,
                },
            }
        ),
        encoding="utf-8",
    )
    (root / "agentic_metrics.json").write_text(
        json.dumps(
            {
                "status": "pass",
                "provider": "ollama",
                "model": "gemma4:e2b",
                "checked_count": 18,
                "metrics": {
                    "agent-rag": {
                        "task_success_rate": 0.1,
                        "prompt_token_count": 3000,
                        "pipeline_latency_ms": 8000,
                    },
                    "agent-gsp": {
                        "task_success_rate": 0.9,
                        "prompt_token_count": 1500,
                        "pipeline_latency_ms": 9000,
                    },
                },
                "paired_metrics": {"task_success_rate": {"mean": 0.8}},
                "verdict": {
                    "operational_gate_pass": True,
                    "publication_gate_pass": True,
                },
            }
        ),
        encoding="utf-8",
    )
    (root / "trace.json").write_text(
        json.dumps(
            {
                "query": "What is traced?",
                "provider": "mock",
                "model": "mock",
                "retrieval": {"evidence_items": [{"evidence_id": "e1", "text": "evidence"}]},
                "mode_traces": [],
            }
        ),
        encoding="utf-8",
    )
    (root / "benchmark_traces" / "q1.json").write_text(
        json.dumps(
            {
                "question_id": "q1",
                "query": "What is traced?",
                "provider": "mock",
                "model": "mock",
                "rows": [
                    {
                        "mode": "raw",
                        "category": "direct",
                        "development_type": "implementation_planning",
                        "difficulty": "easy",
                        "prompt": "raw prompt",
                        "answer": "raw answer",
                        "primary_answer_before_finalization": "raw answer before finalizer",
                        "compiled_finalization": {
                            "status": "applied",
                            "added_units": ["unit-001"],
                        },
                        "citations": [],
                        "claim_cards": [],
                        "coverage_summary": {},
                        "bundle_snapshot": {
                            "task_projection_bundle": {
                                "profile": {
                                    "answer_plan": {
                                        "plan_id": "gspgemma-answer-plan-v3",
                                        "question_slots": [{"slot_id": "slot-001"}],
                                        "coverage_matrix": [
                                            {
                                                "slot_id": "slot-001",
                                                "covered": True,
                                            }
                                        ],
                                    },
                                    "answer_units": [
                                        {
                                            "unit_id": "unit-001",
                                            "canonical_answer": "canonical answer",
                                        }
                                    ],
                                    "answer_contract": {
                                        "contract_id": "gspgemma-answer-contract-v3"
                                    },
                                    "answer_skeleton": {
                                        "skeleton_id": "gspgemma-answer-skeleton-v3"
                                    },
                                }
                            }
                        },
                        "post_answer_verification": {
                            "status": "fail",
                            "uncovered_units": [{"unit_id": "unit-001"}],
                        },
                        "repair_attempt": {
                            "status": "candidate_generated",
                            "candidate_unit_coverage_rate": 1.0,
                        },
                        "model_repair_attempt": {
                            "status": "candidate_generated",
                            "prompt": "repair prompt",
                            "candidate_answer": {"citations": ["e1"]},
                        },
                        "model_repair_candidate_unit_coverage_rate": 1.0,
                        "unsupported_claims": [],
                        "citation_validity": 0.0,
                        "citation_id_validity": 0.0,
                        "claim_support_rate": 0.0,
                        "unsupported_claim_rate": 1.0,
                        "abstention_rate": 0.0,
                        "input_token_count": 10,
                        "context_compression_ratio": 1.0,
                        "supported_claims_per_100_input_tokens": 0.0,
                        "answer_quality_per_input_token": 0.0,
                        "noise_filtering_gain": 0.0,
                        "prompt_workload_score": 1.0,
                        "direct_answer_rate": 0.0,
                        "small_model_efficiency_score": 0.0,
                        "semantic_support_similarity": 0.0,
                        "quality_score": 0.0,
                        "certainty_score": 0.0,
                        "complexity_score": 1.0,
                        "expected_claim_coverage": 0.0,
                        "expected_claim_support_rate": 0.0,
                        "extra_claim_rate": 0.0,
                        "abstention_correctness": 1.0,
                        "thinking_enabled_rate": 0.0,
                        "thinking_tokens_estimate": 0.0,
                        "thinking_overhead_ratio": 0.0,
                        "thinking_quality_gain": 0.0,
                    },
                    {
                        "mode": "rag",
                        "category": "development",
                        "development_type": "multi_stage_plan",
                        "difficulty": "hard",
                        "prompt": "rag prompt",
                        "answer": "rag answer",
                        "citations": ["e1"],
                        "claim_cards": [],
                        "coverage_summary": {},
                        "missed_expected_claims": [
                            {"reason": "not_retrieved", "expected_claim": "missing"}
                        ],
                        "unsupported_claims": [],
                        "citation_validity": 1.0,
                        "citation_id_validity": 1.0,
                        "claim_support_rate": 0.7,
                        "unsupported_claim_rate": 0.3,
                        "abstention_rate": 0.0,
                        "input_token_count": 20,
                        "context_compression_ratio": 1.0,
                        "supported_claims_per_100_input_tokens": 3.5,
                        "answer_quality_per_input_token": 0.03,
                        "noise_filtering_gain": 0.0,
                        "prompt_workload_score": 1.0,
                        "direct_answer_rate": 1.0,
                        "small_model_efficiency_score": 0.5,
                        "semantic_support_similarity": 0.0,
                        "quality_score": 0.8,
                        "certainty_score": 0.7,
                        "complexity_score": 1.0,
                        "answer_unit_coverage_rate": 0.0,
                        "expected_claim_coverage": 0.5,
                        "expected_claim_support_rate": 0.4,
                        "extra_claim_rate": 0.0,
                        "abstention_correctness": 1.0,
                        "thinking_enabled_rate": 0.0,
                        "thinking_tokens_estimate": 0.0,
                        "thinking_overhead_ratio": 0.0,
                        "thinking_quality_gain": 0.0,
                    },
                    {
                        "mode": "compiled",
                        "category": "development",
                        "development_type": "multi_stage_plan",
                        "difficulty": "hard",
                        "prompt": "compiled prompt",
                        "answer": "compiled answer",
                        "citations": ["e1"],
                        "claim_cards": [{"claim_text": "compiled claim", "evidence_id": "e1"}],
                        "coverage_summary": {"covered_terms": ["compiled"]},
                        "selection_decision_log": {
                            "version": "selection-decision-log-v3",
                            "candidate_count": 3,
                            "selected_count": 1,
                            "rejected_count": 2,
                            "limit": 10,
                            "rejection_counts": {"available_not_selected": 2},
                            "decisions": [
                                {
                                    "frame_id": "frame-001",
                                    "claim_id": "claim-001",
                                    "evidence_id": "e1",
                                    "decision": "selected",
                                    "reason": "selected_for_answer_plan",
                                    "obligation_matches": ["reportability"],
                                },
                                {
                                    "frame_id": "frame-002",
                                    "claim_id": "claim-002",
                                    "evidence_id": "e2",
                                    "decision": "rejected",
                                    "reason": "available_not_selected",
                                    "obligation_matches": ["citation_binding"],
                                },
                            ],
                        },
                        "missed_expected_claims": [],
                        "unsupported_claims": [],
                        "citation_validity": 1.0,
                        "citation_id_validity": 1.0,
                        "claim_support_rate": 1.0,
                        "unsupported_claim_rate": 0.0,
                        "abstention_rate": 0.0,
                        "input_token_count": 12,
                        "context_compression_ratio": 1.5,
                        "supported_claims_per_100_input_tokens": 8.3,
                        "answer_quality_per_input_token": 0.08,
                        "noise_filtering_gain": 0.5,
                        "prompt_workload_score": 0.4,
                        "direct_answer_rate": 1.0,
                        "small_model_efficiency_score": 0.9,
                        "semantic_support_similarity": 0.0,
                        "quality_score": 0.9,
                        "certainty_score": 0.9,
                        "complexity_score": 1.0,
                        "answer_unit_coverage_rate": 1.0,
                        "expected_claim_coverage": 0.8,
                        "expected_claim_support_rate": 0.7,
                        "extra_claim_rate": 0.0,
                        "abstention_correctness": 1.0,
                        "thinking_enabled_rate": 0.0,
                        "thinking_tokens_estimate": 0.0,
                        "thinking_overhead_ratio": 0.0,
                        "thinking_quality_gain": 0.0,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


def seed_spanish_reports(root) -> None:
    seed_reports(root)
    (root / "trace.json").write_text(
        json.dumps(
            {
                "query": "¿Qué se traza?",
                "provider": "mock",
                "model": "mock",
                "retrieval": {"evidence_items": [{"evidence_id": "e1", "text": "evidencia"}]},
                "mode_traces": [],
            }
        ),
        encoding="utf-8",
    )
    (root / "benchmark_traces" / "q1.json").write_text(
        json.dumps(
            {
                "question_id": "q1-es",
                "query": "¿Qué se traza?",
                "provider": "mock",
                "model": "mock",
                "rows": [
                    {
                        "mode": "compiled",
                        "category": "observability",
                        "difficulty": "easy",
                        "prompt": "prompt en español",
                        "answer": "respuesta en español",
                        "citations": [],
                        "claim_cards": [{"claim_text": "claim en español", "evidence_id": "e1"}],
                        "coverage_summary": {"covered_terms": ["claim"]},
                        "unsupported_claims": [],
                        "citation_validity": 1.0,
                        "citation_id_validity": 1.0,
                        "claim_support_rate": 1.0,
                        "unsupported_claim_rate": 0.0,
                        "abstention_rate": 0.0,
                        "input_token_count": 10,
                        "context_compression_ratio": 2.0,
                        "supported_claims_per_100_input_tokens": 10.0,
                        "answer_quality_per_input_token": 0.1,
                        "noise_filtering_gain": 0.5,
                        "prompt_workload_score": 0.4,
                        "direct_answer_rate": 1.0,
                        "small_model_efficiency_score": 0.9,
                        "semantic_support_similarity": 0.0,
                        "quality_score": 0.9,
                        "certainty_score": 0.9,
                        "complexity_score": 1.0,
                        "expected_claim_coverage": 1.0,
                        "expected_claim_support_rate": 1.0,
                        "extra_claim_rate": 0.0,
                        "abstention_correctness": 1.0,
                        "thinking_enabled_rate": 0.0,
                        "thinking_tokens_estimate": 0.0,
                        "thinking_overhead_ratio": 0.0,
                        "thinking_quality_gain": 0.0,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


def test_write_ui_assets_embeds_reports(tmp_path) -> None:
    seed_reports(tmp_path)

    target = write_ui_assets(tmp_path)
    html = target.read_text(encoding="utf-8")
    data = load_ui_data(tmp_path)

    assert target == tmp_path / "ui" / "index.html"
    assert "GSP-Gemma Trace Explorer" in html
    assert "Prompt Sent To Model" in html
    assert "DB / Stored Data" in html
    assert "Selected benchmark question" in html
    assert "category:" in html
    assert "claim_cards" in html
    assert "coverage_summary" in html
    assert "selection_decision_log" in html
    assert "reasoning_contract" in html
    assert "deterministic_support_audit" in html
    assert "rejected_with_obligation_matches" in html
    assert "model_repair_attempt" in html
    assert "primary_unit_coverage" in html
    assert "repair_prompt" in html
    assert "answer_plan" in html
    assert "compiled_finalization" in html
    assert "primary_answer_before_finalization" in html
    assert "Development Audit" in html
    assert "Robustness" in html
    assert "Held-out Semantic Signal" in html
    assert "semantic_heldout" in html
    assert "semantic.verdict?.public_claim_ready" in html
    assert "Repeatability Signal" in html
    assert "semantic_repeatability" in html
    assert "Adaptive Router Signal" in html
    assert "semantic_router" in html
    assert "routing_decided_before_generation" in html
    assert "Agentic Environment Grounding" in html
    assert "modesForQuestion(question).map" in html
    assert 'innerHTML = modes.map' not in html
    assert "compiled_action_program" in html
    assert "primary_model_proposal" in html
    assert "deterministic_simulation" in html
    assert data["agentic"]["metrics"]["agent-gsp"]["task_success_rate"] == 0.9
    assert data["semantic_repeatability"]["e2b"]["run_count"] == 3
    assert data["semantic_router"]["route_summary"]["selected_mode_counts"]["rag"] == 12
    assert data["semantic_heldout"]["paired_count"] == 20
    assert "Top-k sensitivity" in html
    assert "Ablations" in html
    assert "architecture_portable_signal" in html
    assert "answer units: N/A" in html
    assert "multi_stage_plan" in html
    assert "Critical Rows" in html
    assert "small_model_efficiency_score" in html
    assert "prompt_workload_score" in html
    assert "quality_score" in html
    assert "certainty_score" in html
    assert "categoryFilter" in html
    assert "difficultyFilter" in html
    assert "thinkingFilter" in html
    assert "stored chunk" in html
    assert data["benchmark_traces"][0]["question_id"] == "q1"


def test_write_ui_assets_embeds_spanish_variant(tmp_path) -> None:
    reports = tmp_path / "reports"
    reports_es = tmp_path / "reports-es"
    seed_reports(reports)
    seed_spanish_reports(reports_es)

    target = write_ui_assets(reports)
    html = target.read_text(encoding="utf-8")
    data = load_ui_data(reports)

    assert "variantSelect" in html
    assert "Español" in html
    assert "Consulta" in html
    assert "BD / Datos Almacenados" in html
    assert "Prompt Enviado Al Modelo" in html
    assert len(data["variants"]) == 2
    assert data["variants"][1]["locale"] == "es"
    assert data["variants"][1]["benchmark_traces"][0]["query"] == "¿Qué se traza?"


def test_ui_cli_build_only_writes_index(tmp_path) -> None:
    seed_reports(tmp_path)

    result = runner.invoke(app, ["ui", "--reports", str(tmp_path), "--build-only"])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "ui" / "index.html").exists()
    assert "Trace Explorer UI written" in result.output
