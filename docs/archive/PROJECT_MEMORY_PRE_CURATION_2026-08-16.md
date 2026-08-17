> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Memoria previa a la curación 0.2. No describe el estado vigente; consulte `docs/README.md`, `docs/internal/PROJECT_MEMORY.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Project Memory - Current Canonical State

Updated: 2026-08-13

Historical execution notes through 2026-07-09 are preserved in
`docs/history/PROJECT_MEMORY_HISTORY_THROUGH_2026-07-09.md`. Chronological work
after that date remains in `IMPLEMENTATION_PROGRESS.md`. This file contains only
the current project interpretation and finite next gates.

## Current Objective

Demonstrate one precise GSP advantage over plain RAG: a small model should perform
better when retrieved evidence is predigested offline into provenance-backed
facts, version status, constraints and typed relations, then packed as a compact
reasoning program.

Universal superiority over RAG is not the objective. The target tasks require
multiple evidence units, causal or procedural relations, current-vs-legacy
arbitration, negative evidence, citation fidelity or explicit abstention.

Graph-compiled remains paused. The active evidence has two bounded tracks:

- proposition-first semantic compiled over the exact same chunks already
  retrieved for RAG;
- agentic environment grounding, where GSP compiles state, typed tools,
  prohibitions, dependencies and provenance into an executable action program.

## Current Research Candidate

Primary held-out report:
`reports-stage12-semantic-heldout-e2b-v1`.

Frozen inputs and audit:
`reports-stage12-semantic-heldout-freeze` and
`examples/semantic_ceiling_manifest.json`.

Calibration history:
`reports-stage12-semantic-calibration-e2b-v3`.

Method:

- 30 organic technical questions partitioned before the primary run;
- 10 calibration rows and 20 held-out rows;
- Ollama `gemma4:e2b`;
- `thinking=off`;
- RAG and compiled receive the exact same retrieved chunk set;
- compiled does not receive `expected_claims` or any runtime gold;
- exact upstream GSP TaskProjectionBundle remains the public contract;
- the held-out evaluator uses 1,000 paired bootstrap iterations and 95%
  intervals;
- code, datasets, corpus, obligation profiles and dependency locks were hashed
  before the held-out run.

Held-out top-k 8, 20 paired questions:

| Metric | RAG | semantic compiled | delta | CI95 |
| --- | ---: | ---: | ---: | ---: |
| quality | 0.698924 | 0.735750 | +0.036826 | [-0.065349, +0.146917] |
| content quality | 0.673217 | 0.752308 | +0.079091 | [+0.003963, +0.164872] |
| expected support | 0.450000 | 0.525000 | +0.075000 | [-0.100000, +0.241667] |
| claim support | 0.746667 | 0.705000 | -0.041667 | [-0.218333, +0.148333] |
| unsupported | 0.253333 | 0.295000 | +0.041667 | [-0.148333, +0.216667] |
| input tokens | 370.45 | 158.85 | -211.60 | [-228.70, -194.55] |
| prompt tokens | 828.25 | 753.10 | -75.15 | [-120.45, -28.60] |
| output tokens | 280.05 | 123.85 | -156.20 | [-276.05, -58.80] |
| latency ms | 7919.65 | 5501.98 | -2417.67 | [-4298.91, -923.26] |
| quality / 1k input tokens | 1.905284 | 4.973382 | +3.068098 | [+2.375674, +3.869973] |

Content-quality wins/ties/losses are `12/1/7`. No row has excessive leave-one-out
influence. The content-quality interval is positive by a narrow margin; aggregate
quality, expected support, claim support and unsupported remain statistically
inconclusive.

The defensible claim is therefore limited: on this frozen held-out set, semantic
compiled improved content quality, input compression, output length, efficiency
and latency. It has not yet demonstrated better factual support or lower
unsupported output.

## Top-k Sensitivity

At top-k 5, semantic compiled improves content and expected support, and is faster,
but uses 92.5 more total model tokens:

- content delta: `+0.085439`, CI95 `[+0.027747, +0.136905]`;
- expected-support delta: `+0.187500`, CI95
  `[+0.054166, +0.308333]`;
- total-token delta: `+92.50`, CI95 `[+2.375, +193.625]`;
- latency delta: `-860.50 ms`, CI95 `[-1664.99, -97.94]`.

Interpretation: compiled should not be forced. It is most useful when the raw RAG
context is large/noisy enough that semantic predigestion replaces model cleanup
work. With already-short context, it may buy coverage at a token cost.

## Implemented Semantic Kernel

- deterministic sentence propositions with exact source/span provenance;
- support hashes and local context;
- document/sentence status: current, legacy, draft and deprecated;
- modality and generic reasoning roles;
- explicit causal, procedural, dependency and version relations;
- internal navigation edges separated from model-exposed typed relations;
- role-aware marginal packing with a per-candidate decision log;
- reserved `precedes` path for sequence/procedure questions;
- query reasoning contract inferred without gold or an LLM;
- explicit missing-support inventory and sufficiency gate;
- compact `REASONING_EVIDENCE_PACKET_V3` prompt without answer blueprint;
- deterministic citation-alias resolution;
- deterministic per-claim support audit;
- Trace Explorer Semantic panel.

The exact upstream schemas remain authoritative. The reasoning packet is embedded
as an allowed profile extension of the exact upstream TaskProjectionBundle; no
reduced public schema was created.

## Kernel10 Transfer

Useful Kernel10 patterns are now implemented, not merely documented:

- evidence-first arbitration;
- current/legacy/draft status;
- evidence inventory and evidence boundary;
- partial/not-supported behavior through missing-support and sufficiency;
- deterministic query/result structure;
- diagnostics by pipeline layer.

The narrative graph, temporal engine and style engine were intentionally not
ported. They add a new domain before the semantic-offload hypothesis is validated.

## Known Losses

RAG wins seven held-out rows by content quality:

- all three `multi_stage_plan` rows lose; their query contract was inferred as
  `direct_synthesis`, so the explicit `precedes` chain was not reserved;
- two `e2e_audit` rows lose; both had a failed compiled sufficiency gate and are
  candidates for routing to RAG before generation;
- one `constraint_decision` and one `implementation_planning` row lose.

Across compiled held-out rows, missed expected claims are classified as:
`selected_not_answered=25`, `not_retrieved=14`,
`extracted_not_selected=11`, `answered_not_cited=5`, and
`retrieved_not_extracted=3`. These are post-hoc diagnostics only; no gold is used
to construct the runtime packet.

No held-out correction is authorized. These failures feed the already-planned
adaptive router and a future calibration-only improvement to procedural-intent
inference. Graph-compiled remains paused.

## Historical Baseline

The frozen v1 release under `reports-release/gsp-gemma-v1` remains an honest
historical baseline. Its forced legacy compiled route did not beat RAG on content,
tokens or latency. The 2026-08-11 audit is preserved at
`docs/PROJECT_E2E_RECRUITER_AUDIT_2026-08-11.md`.

The proposition-first semantic kernel was created specifically in response to
that negative audit. Historical v1 numbers must not be presented as current
semantic-kernel results.

## Repeatability And Model Size

Three frozen Gemma 4 E2B repetitions over the same 20 held-out questions are
recorded under `reports-stage12-semantic-repeatability-e2b-r1` through `r3`.
Their content deltas are `+0.079091`, `+0.079091`, and `+0.072168`.

The hierarchical question-level result is `+0.076783`, CI95
`[+0.001527, +0.159359]`. The predictive interval for one future run is
`[-0.001958, +0.169102]`, so the average repeated effect is positive but one
future run remains uncertain. Exact output hashes agree on `26/40`
question/mode pairs; this is diagnostic and not semantic equivalence.

Gemma 4 E4B was run secondarily over the same inputs. Its content delta is
`-0.014780`, CI95 `[-0.079474, +0.047115]`. Claim support is significantly
worse (`-0.163333`, CI95 `[-0.300833, -0.036667]`) and unsupported output is
significantly higher (`+0.163333`, CI95 `[+0.035833, +0.297500]`). The current
semantic-compiled benefit is therefore an E2B-specific signal, not a universal
Gemma 4 result.

## Adaptive Router Result

Canonical report: `reports-stage12-semantic-router-e2b-v2`.

The router compiles and projects first, then chooses RAG or compiled before any
generation. It sees no answer metrics or expected claims. Compilation/projection
cost is included in the auto path. On the 20 frozen held-out rows it chose RAG
15 times and compiled 5 times.

| Metric | RAG | auto | delta | CI95 |
| --- | ---: | ---: | ---: | ---: |
| aggregate quality | 0.698924 | 0.692341 | -0.006583 | [-0.025750, +0.008833] |
| content quality | 0.673217 | 0.692704 | +0.019487 | [+0.002308, +0.040128] |
| expected support | 0.450000 | 0.491667 | +0.041667 | [0.000000, +0.091667] |
| claim support | 0.746667 | 0.691667 | -0.055000 | [-0.135000, +0.005000] |
| unsupported | 0.253333 | 0.308333 | +0.055000 | [-0.005000, +0.135000] |
| quality / 1k input | 1.905284 | 2.816168 | +0.910884 | [+0.248514, +1.821649] |
| input tokens | 370.45 | 315.45 | -55.00 | [-99.10, -18.55] |
| pipeline latency ms | 7664.39 | 7652.90 | -11.49 | [-306.35, +191.10] |

The operational gate passes: every decision was pre-generation, frozen and
gold-free. The public-router gate fails because unsupported/claim-support safety
is inconclusive and nominally worse. Held-out routing rules will not be tuned on
these rows.

## Agentic Environment Grounding Result

Canonical report: `reports-agentic-heldout-e2b-v1`.

The benchmark contains 30 organic scenarios over software development,
audiovisual production and legal data acquisition: 9 calibration and 21 frozen
held-out. Agent + RAG and Agent + GSP receive the same retrieved evidence,
environment snapshot and typed tool inventory. All 42 model proposals were
generated before the private gold was loaded.

| Metric | Agent + RAG | Agent + GSP | delta | CI95 |
| --- | ---: | ---: | ---: | ---: |
| task success | 0.095238 | 0.523810 | +0.428571 | [+0.142857, +0.714286] |
| valid action rate | 0.500000 | 1.000000 | +0.500000 | [+0.285714, +0.714286] |
| environment grounding | 0.523810 | 1.000000 | +0.476190 | [+0.285714, +0.714286] |
| unsupported action | 0.166667 | 0.000000 | -0.166667 | [-0.309524, -0.023810] |
| stale-state error | 0.285714 | 0.000000 | -0.285714 | [-0.476190, -0.095238] |
| provenance completeness | 0.666667 | 0.761905 | +0.095238 | [-0.238095, +0.380952] |
| prompt tokens | 3543.33 | 1303.90 | -2239.43 | [-2447.67, -2019.43] |
| output tokens | 276.05 | 348.33 | +72.29 | [+2.43, +159.05] |
| pipeline latency ms | 10723.59 | 10121.48 | -602.11 | [-3491.35, +1596.64] |

GSP wins/loses/ties are `11/2/8`. It reduces prompt tokens by 63.2%. Latency is
nominally lower but statistically inconclusive, and output is longer. The
compiled route succeeds on the same 11/21 rows as the final GSP proposal. The
model follows the exact route on 16/21; the finalizer adds zero tools and
reorders zero rows. The advantage therefore comes from pre-generation route
compilation, not gold-aware repair.

The strict publication gate fails because provenance completeness is 0.761905,
not 1.0. Five no-action rows lack citations; four are otherwise correct
clarification decisions. Ten GSP routes still fail: three under-cover required
actions, three over-execute beyond task scope and four choose the wrong boundary
disposition. These limitations are frozen and will not be tuned on the held-out
rows. Full analysis: `reports-agentic-heldout-e2b-v1/REPORT_AGENTIC_HELDOUT_DEEP_AUDIT.md`.

## Verification State

- latest full suite after the Spanish-first agentic review tooling:
  `210 passed in 592.01s`;
- full `uv run ruff check .`: pass;
- exact upstream hash verification: pass;
- schema registry and contract validation: pass;
- upstream fixture replay: pass;
- dataset audit: 30 rows, 10 calibration, 20 held-out, zero failures and zero
  warnings;
- held-out freeze: 64 artifacts, zero hash failures, manifest SHA-256
  `1f2d04dcde6a76dce214a4b89cb941d8da267118d54e26ea652f8ed53699be01`;
- benchmark integrity: 20 exact RAG/compiled pairs, comparable primary protocol,
  `thinking=off`, anti-gold pass and no provider retry;
- agentic Trace Explorer generated at
  `reports-agentic-heldout-e2b-v1/ui/index.html`;
- Playwright/Edge E2E renders the agentic summary and per-row compiled action
  program with zero console errors;
- blind agentic reviewer and second-gold reviewer build and serve successfully;
- Spanish review catalog covers all 30 tasks, 29 typed tools, 15 environment
  objectives and 15 evidence paragraphs without changing technical identifiers;
- the blind reviewer renders structured decisions/actions in Spanish instead of
  raw English JSON; free-text model summary/reason remains original and is exposed
  as optional browser-translatable prose;
- Playwright/Edge verified the Spanish blind and gold pages at desktop/mobile
  sizes with zero console errors; local decision/rubric persistence passed and
  the temporary browser state was cleared;
- blind public-folder audit found no mode labels, answer-key mapping, gold
  evaluation, route diagnostics or task-success metrics;
- the second-gold interface is now explicitly guided for a non-expert owner:
  every criterion has a plain-language question, `No puedo determinar` is a
  first-class outcome, and seven deterministic structural checks explain their
  evidence without claiming semantic correctness;
- the 30 proposed gold contracts pass all seven displayed mechanical checks;
  the browser console is clean and the generated pack now carries each typed
  tool's exact `input_schema` so argument validation is real rather than inferred;
- owner-assisted exports are labelled `owner_assisted_human` with
  `independent_expert_review_complete=false`; unresolved cases can be exported as
  `agentic_gold_expert_followup.json` for a focused independent review;
- the user's 21-row blind review was received and validated with all six rubric
  scores per row, zero missing decisions, zero duplicates and zero ties; stored
  under `reports-agentic-heldout-e2b-v1/human-review/` with SHA-256
  `63dc70d1907320a6d1cb9022f0d8d3caf88303dc33a1a53f0eae621118444ddd`;
- A/B remains undecoded until the independent second-gold review is exported;
- the held-out manifest passed with 69/69 artifacts before generation, SHA-256
  `09dd9bf44e08bcccf1ce8fd3efbe140dc8ed836b6aa74d34677ac92ea8bb9d60`;
- current source differs from that held-out freeze only through subsequent
  report/reviewer/UI work; Gate 6 must create a fresh publication freeze.
- repeatability freeze: pass; E2B uses one shared manifest across three runs;
- E4B secondary run completed after isolating Ollama to one loaded model;
- canonical router freeze: 66 artifacts, SHA-256
  `4c84a4515d4257ad27592e1118f79e62dee88187e4b07709ba9f38f0055807c9`;
- router integrity: 20 exact RAG/auto pairs, all decisions before generation,
  no runtime gold, contract/upstream/fixture gates pass.

## Completed Gates

1. **Held-out semantic benchmark: PASS with a limited positive signal**
   - dataset expanded and partitioned before evaluation;
   - all inputs frozen before the primary held-out run;
   - content quality and efficiency are positive;
   - support/unsupported are explicitly retained as inconclusive limitations.
2. **Repeatability and model-size validation: PASS as an experiment**
   - repeated E2B mean content effect is positive;
   - one future run remains uncertain;
   - E4B does not reproduce the content advantage and degrades support.
3. **Real adaptive route: operational PASS, public-claim FAIL**
   - route decisions occur before generation and include compilation cost;
   - content and token efficiency improve;
   - support safety is not demonstrated, so the router is not a headline claim.
4. **Agentic environment grounding: experiment PASS, strict publication subgate FAIL**
   - held-out task success improves by 0.428571 with positive paired CI95;
   - GSP uses 63.2% fewer prompt tokens and eliminates unsupported/stale-state
     actions in this simulator;
   - route diagnostics prove that the finalizer did not add or reorder tools;
   - no-action provenance remains incomplete, so this result is not yet the
     frozen public release.

## Portfolio Release Decision - 2026-08-15

The owner correctly reported that approvals based only on the automatic structural
checks are not an independent semantic validation. Those marks may be retained as
owner-assisted comprehensibility feedback, but they must not enter headline metrics
or be described as expert/human gold validation.

The project now separates two readiness levels:

- **GitHub portfolio release:** may proceed with the current frozen automated
  metrics, explicit limitations and no claim of independent human validation;
- **scientific/peer-reviewed claim:** remains blocked on independent gold review,
  additional external validation, repetitions and broader experimental evidence.

## Remaining Portfolio Work - Exactly Four Deliverables

1. **Distribution hygiene and legal/public prerequisites**
   - add an explicit repository license and notices after confirming upstream reuse
     rights;
   - make canonical upstream bootstrap publicly reproducible rather than dependent
     on a private CI secret;
   - define strict wheel/sdist include/exclude rules and prove no private, temporary
     or generated evaluation artifacts are shipped.
2. **Easy package and stable public surface**
   - retain the `gspgemma` console entry point, add a small stable Python API and a
     one-command `doctor`/demo path;
   - package required obligation profiles/resources and support clean installation
     outside the repository;
   - verify wheel and sdist in fresh isolated environments with mock first and a
     bounded Ollama/Gemma 4 smoke second.
3. **Current user and internals documentation**
   - write a Spanish-first installation/use guide with mock, Ollama, custom corpus,
     post-RAG integration, reports and troubleshooting;
   - replace stale algorithm descriptions with one source-linked internal report for
     the current proposition-first semantic compiler and agentic route compiler;
   - keep historical compiled/graph experiments clearly separated from current code.
4. **Frozen portfolio publication**
   - select one small auditable report set, freeze code/prompts/data/report hashes,
     run contract/fixture/test/lint/package gates and publish from one clean commit;
   - label the blind owner review as supplemental and human gold validation as not
     performed;
   - tag/push only after the clean-install quickstart works from the release artifact.

Packaging audit evidence from 2026-08-15: the wheel built at 220,322 bytes, but the
sdist was 61,630,235 bytes with 1,263 entries and incorrectly included Playwright
logs/screenshots and a temporary `human_eval_answer_key.json`. The wheel contains
Python modules but not repository-level obligation profiles or examples. No LICENSE
file exists, and public CI currently requires the secret
`GSPGEMMA_UPSTREAM_ARCHIVE_URL`. Publication is blocked until these are corrected.

No graph expansion, new model matrix or new benchmark family precedes these four
deliverables. Live/agent-in-environment testing is a valuable later product-validation
track, not a substitute for scientific human validation and not part of this release.

## Current Portfolio Release Candidate 0.2 - 2026-08-16

This section supersedes the four-item pending list above for current operational
status.

### Deliverable 1 - Distribution Hygiene: Complete In Source

- Project metadata is version `0.2.0` and declares MIT for this implementation.
- `NOTICE.md` separates the external canonical upstream from implementation
  licensing.
- Wheel force-includes obligation profiles, demo corpus/dataset and
  `upstream.lock.json`.
- Sdist uses an explicit allowlist and excludes temporary, private, generated and
  answer-key paths.
- `scripts/audit_distribution.py` enforces the distribution policy.
- CI accepts a public repository variable before its backward-compatible secret.
- `scripts/build_upstream_release_asset.py` produced and verified a 283-file-hash
  external transport; the package remains outside the implementation tree.
- `upstream-bootstrap` rejects unsafe ZIP members, wrong manifest digest, multiple
  packages and destinations inside the implementation workspace.

### Deliverable 2 - Public Package And API: Complete

- Stable imports: `GSPCompiler`, `CompilationResult`, `GSPRunResult`.
- `compile_bundle` validates exact upstream Evidence, Candidate, Compilation,
  Validation, Uncertainty and TaskProjection artifacts and never accepts gold.
- `run_corpus` provides the reference SQLite FTS5 -> reasoning packet -> compiled
  -> model/report path.
- New CLI commands: `doctor`, `init`, `demo`, `upstream-bootstrap`.
- Clean-wheel smoke passed for import, workspace init, mock doctor and full mock
  demo with contract/hash/fixture gates.
- Generated `demo.html` exposes query, evidence, prompt, answer and exact validation.

### Deliverable 3 - Current Documentation: Complete

- `docs/USER_GUIDE_ES.md` is the Spanish-first install/use/troubleshooting guide.
- `docs/GSP_INTERNALS_V0_2.md` is the current source-linked algorithm report.
- `docs/REPRODUCIBILITY.md` and
  `docs/PORTFOLIO_RELEASE_NOTES_V0_2.md` define gates and claim scope.
- The June answer-blueprint algorithm report is explicitly marked superseded.
- README now starts with the installable demo and a recruiter inspection path.

### Deliverable 4 - Frozen Publication: In Final Freeze

- Source verification: `220 passed in 220.56s`.
- `uv run ruff check .`: pass.
- README executable-contract tests: pass.
- Distribution and clean-install smoke: pass on the pre-freeze candidate.
- A bootstrap test initially placed an exact upstream copy under a temporary local
  name. The non-degradation guard correctly failed 14 downstream tests. The copy
  was removed and bootstrap now refuses all in-workspace targets; the full suite
  then passed.
- Remaining finite local operations: commit the source candidate, rebuild artifacts
  from that clean commit, run `scripts/verify_release.py`, generate the compact
  release manifest and commit the publication evidence.
- Remaining external GitHub action after local freeze: create/configure the remote,
  upload the immutable upstream ZIP and distribution assets, set the public URL,
  push/tag, and observe public CI.

Independent technical gold validation remains **not performed**. This blocks a
scientific claim, not the explicitly limited GitHub engineering portfolio release.

## Historical Local Portfolio Freeze RC1 - 2026-08-16

This freeze is preserved as RC1 history and is superseded by the RC2 demo-quality
closeout below.

- Frozen source commit: `07776dac66e069985cf30b747373c1d0b5cc29ca`.
- Frozen evidence root: `reports-release/gsp-gemma-v0.2-rc1/`.
- Manifest: `gspgemma.portfolio-release.v2`, 299 tracked source files and eight
  compact release artifacts.
- Wheel: 229,150 bytes, SHA256
  `f3df7d74927fb0fa95c6e04ad79ff652f09c6e01c60defacd3e4eaa7a962422b`.
- Sdist: 229,993 bytes, SHA256
  `90f62cfaf4bb057a19931b2665c8823b9ef496d6d26d872f91f144ebb443a7e4`.
- Distribution audit: pass, 58 wheel entries, 71 sdist entries, zero forbidden
  artifacts.
- Unified verification: 9/9 checks pass.
- Post-commit regression: `220 passed in 193.51s`.
- Post-commit Ruff: pass.
- Isolated wheel `init`, mock `doctor` and mock `demo`: pass.
- Exact upstream hash, schema registry and fixture replay gates: pass.

The local release is ready to be attached to a GitHub repository. The remaining
actions are external publication operations only: configure a remote, upload the
immutable upstream transport and Python assets, set the public upstream URL, push
the branch/tag and observe GitHub Actions. They do not require further compiler
changes.

Scientific validation remains separately open. Owner-assisted review is
supplemental, independent expected-claims review is `not_performed`, broad
cross-model portability is unproven, and universal GSP-over-RAG is not claimed.

## RC2 Pre-Freeze Demo-Quality Closeout - 2026-08-16

- The RC1 wheel passed exact and mock gates, but the first real installed-wheel
  `gemma4:e2b` demo used a factual query that produced one correct answer unit plus
  three lateral facts. It was technically valid but not an acceptable recruiter
  demonstration of the selective semantic-compilation thesis.
- The packaged corpus now contains `release_decision.md`. The demo query requires
  current validation, explicit operator approval, rollback on a failed gate and
  rejection of superseded legacy guidance.
- A regression checks that all three critical surfaces, approval, rollback and
  supersession, reach the actual model prompt.
- A second smoke exposed that `gspgemma init` still copied adversarial `sample.md`;
  after an Ollama auto-update, Gemma repeated its intentionally invalid statement.
  The product demo and adversarial benchmark resources are now separate under
  `examples/demo/` and `examples/corpus/`.
- Isolated pre-freeze RC2 wheel smoke with `gemma4:e2b` passed in 4,428.226 ms and
  returned exactly three cited bullets covering validation plus approval, rollback
  and superseded-guidance rejection, with three evidence items from one curated
  source and no lateral claim.
- Focused tests: 10 passed; final full source regression:
  `220 passed in 214.65s`; Ruff and `git diff --check`: pass; final candidate
  distribution audit: pass with 58 wheel and 73 sdist entries.
- RC1 remains tagged and immutable as history. The first RC2 source commit
  `feee8b64a5f3b10ac179bff5aedfaf11918e0573` is superseded by this resource-isolation
  closeout. RC2 still requires a clean source commit, rebuild from that commit,
  unified release verification, frozen manifest, evidence commit and local RC2 tag.

## Current Portfolio Release RC2 Frozen - 2026-08-16

This section supersedes all prior operational release-candidate sections.

- Frozen source commit: `8053141fd5ccc40a65fb87e3c2d79968fcc93910`.
- Frozen evidence root: `reports-release/gsp-gemma-v0.2-rc2/`.
- Manifest: `gspgemma.portfolio-release.v2`, 310 tracked source files and eight
  compact release artifacts.
- Wheel: 229,473 bytes, SHA256
  `dce2c774e023c508fb359a171f841c4d0a113d16d0da1ca428f61b6306ca33ad`.
- Sdist: 231,061 bytes, SHA256
  `7025abbb0544ff2fc4759f2f8a1f760bf7b4c56bd80c4da866e02c0f14755fe3`.
- External exact-upstream ZIP: 338,670 bytes, SHA256
  `eeb6ab97ed0f339697767f0ce7fd124d35279edaf98f7f2a1c7527cf9e2646e8`;
  283 manifest entries verified. It remains outside Git history and is ready as a
  GitHub Release asset.
- Unified release verification: 9/9 pass, including exact upstream, schemas,
  fixtures, `220 passed in 208.00s`, Ruff, distribution audit and isolated wheel
  mock init/doctor/demo.
- Release JSON/Markdown artifacts are canonical LF and wheel/sdist are explicitly
  binary in `.gitattributes`. An index audit verifies that all 8 manifest artifacts
  have identical staged/worktree bytes, so line-ending normalization cannot
  invalidate release SHA256 values.
- Final isolated-wheel Gemma smoke: `gemma4:e2b`, thinking off, 21,335.667 ms on
  the final run; exactly three cited bullets, three evidence items, one curated
  source, no adversarial fixture and exact validation pass. A warm candidate run
  took 4,428.226 ms, so latency is reported as environment-sensitive.
- Local implementation deliverables: 4/4 complete. Scientific validation remains
  explicitly outside this engineering release.

Exactly four external publication actions remain:

1. create or configure the GitHub remote;
2. upload wheel, sdist and immutable upstream ZIP as release assets;
3. set public repository variable `GSPGEMMA_UPSTREAM_ARCHIVE_URL` to that ZIP;
4. push branch/tags and observe GitHub Actions.
