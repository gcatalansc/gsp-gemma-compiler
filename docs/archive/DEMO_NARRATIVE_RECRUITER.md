> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Recruiter Demo Narrative

## Positioning

This project is not a chatbot and not a generic RAG demo. It is an AI engineering slice that tests whether local Gemma 4 models answer development/planning questions better when evidence is compiled into validated semantic packets before the final generation step.

The honest claim:

- In short factual QA, RAG can compete and may win.
- In development/planning tasks, `compiled` is designed to win because it gives the model an executable answer plan.
- `graph-compiled` is an experimental annex and is not part of the current headline result.

The current research candidate is stronger but remains a pilot: on eight organic
semantic-offload questions with Gemma 4 E2B, `thinking=off`, and the exact same
RAG-retrieved chunks, proposition-first `compiled` improved content quality by
`+0.0766` (paired bootstrap IC95 `[+0.0115, +0.1381]`) while using 278 fewer
model tokens and 3.1 seconds less latency on average at `top-k=8`. This is not yet
the frozen public claim because the set has only eight questions.

## What To Show

1. Contracts:
   - upstream hash verification;
   - schema validation;
   - fixture replay.

2. Pipeline:
   - stored corpus chunks;
   - retrieved evidence;
   - EvidenceBundle;
   - CandidateBundle;
   - CompilationBundle;
   - TaskProjectionBundle;
   - prompt sent to the model;
   - answer, citations, and metrics.

3. Benchmarks:
   - factual QA report for precision and traceability;
   - development/planning report for multi-unit reasoning;
   - robustness reports for top-k sensitivity, ablations, v4 interpretation, statistics, Spanish development, external corpora, and human blind evaluation.
   - current development report: `reports-development-e2b-v7`, where `compiled` quality is `0.800829` vs RAG `0.629796`, with unsupported `0.013636`.
   - current natural external state: technical and noisy are near ties, policy still loses.
   - use Noisy natural as a limitation-aware example: RAG quality `0.739821`, compiled quality `0.736988`, delta `-0.002833`, unsupported `0.051309`.
   - Spanish v13 report: Gemma 4 E2B, 20 Spanish development/planning rows, `compiled` wins 15/20.
   - semantic-offload ceiling pilot: `reports-stage12-semantic-e2b-think-off-v5`,
     with the full reasoning packet, deterministic support audit, and paired
     bootstrap in `docs/REPORT_STAGE12_SEMANTIC_OFFLOAD_CEILING.md`.

4. UI:
   - open `reports-development-e2b-v4/ui/index.html` or `reports-development-e4b-v4/ui/index.html`;
   - inspect the RAG-win rows listed in `reports-robustness-v4-audit/REPORT_DEVELOPMENT_V4_INTERPRETATION_AUDIT.md`;
   - show that weaknesses are not hidden;
   - open the `Robustness` panel when generated.

## Talking Points

- GSP compiled is not "shorter RAG"; it is a deterministic compiler layer that turns retrieved text into structured answer obligations.
- The new semantic kernel goes further than answer obligations: it atomizes the
  retrieved chunks into provenance-backed propositions, assigns generic reasoning
  roles, resolves current/legacy status, exposes only typed causal/procedural
  relations, and packs a compact evidence program for the small model.
- Gemma receives less cleanup and planning work: claims, citations, slots, restrictions, and answer units are prepared before generation.
- In v4, E4B benefits more than E2B in quality and win count. The stronger claim is not "compiled eliminates model-size dependence"; it is "compiled helps models with stronger instruction following execute structured answer obligations with fewer unsupported claims."
- The benchmark separates comparable runtime from post-hoc gold evaluation.
- The project reports unsupported claims, missed expected claims, and failure causes instead of hiding them.
- The public narrative is scoped: `compiled` is strongest when the task requires planning, audit, constraints, and multi-unit coverage.
- The current external natural evidence is promising but not closed: technical and noisy are near ties, policy remains negative.
- Be precise: v13 proves cross-corpus robustness with Gemma 4 E2B. It does not yet prove broad cross-model portability.
- The strongest Stage 13 case is versioned/noisy evidence with current-vs-legacy conflict:
  `reports-stage13-native-version-conflict-e2b-v3` shows `compiled` beating RAG
  in quality, content quality, expected support, claim support, and unsupported
  control while surfacing current/legacy evidence pairs.
- `qwen3:4b` is not portability evidence yet: the redesigned fallback improves
  one smoke row but still loses to RAG overall, so do not run or present a full
  non-Gemma matrix from this state.
- The failure audit shows the main remaining bottlenecks are selector/packer calibration, policy planning coverage, and final-answer drift into generic unsupported phrasing.
- The Qwen critique is valid: simple factual QA may not justify compilation overhead, GSP is not plug-and-play, and domain/task slot design remains a maintenance cost.
- Spanish robustness is real but still smaller than the English 66-row suite, so it should be shown as a positive bilingual signal rather than a fully closed bilingual benchmark.

## What Not To Claim

- Do not claim universal superiority over RAG.
- Do not claim independence from model size.
- Do not claim production readiness.
- Do not claim graph-compiled is validated as the winner.
- Do not claim compiled is the right route for every simple factual lookup; a router should allow RAG to handle simple factual QA.
- Do not call the external v13 table cross-model unless it includes multiple evaluated model families.
- Do not use `qwen3:4b` as cross-model proof until its compiled fallback smoke
  at least ties RAG on a stratified subset.
- Do not claim natural external-question generalization from templated external corpora.
- Do not claim LM Studio, connectors, auth, long-term memory, MT5, or distributed runtime are implemented.
- Do not present mock results as Ollama/Gemma results.
- Do not claim the human blind evaluation is complete until two technical reviewers have scored the A/B package.
- Do not present the eight-row semantic-offload pilot as generalization. Present
  it as the first statistically positive ceiling signal and show the finite
  held-out validation gates.
