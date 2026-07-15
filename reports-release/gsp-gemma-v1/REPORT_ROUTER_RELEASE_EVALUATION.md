# Router Auto Release Evaluation

The router uses only the query, retrieved evidence, compiled projection, and deterministic sufficiency gate. It does not use expected claims or benchmark scores.

| mode | quality | content | claim support | unsupported | total tokens | pipeline ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| rag | 0.729 | 0.678 | 0.825 | 0.175 | 668.8 | 5697.0 |
| compiled | 0.716 | 0.599 | 0.935 | 0.065 | 1573.8 | 6863.3 |
| router_auto | 0.752 | 0.651 | 0.938 | 0.062 | 982.9 | 5884.5 |

- RAG routes: `14`
- compiled routes: `6`

## Decisions

| question | selected | reason | RAG quality | compiled quality |
| --- | --- | --- | ---: | ---: |
| noisy-natural-q01 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.736 | 0.691 |
| noisy-natural-q02 | compiled | query_requests_auditable_noise_arbitration | 0.600 | 0.732 |
| noisy-natural-q03 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.807 | 0.707 |
| noisy-natural-q04 | compiled | query_explicitly_requests_conflict_or_version_resolution | 0.807 | 0.864 |
| noisy-natural-q05 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.786 | 0.752 |
| noisy-natural-q06 | rag | untargeted_noisy_development_query_prefers_plain_retrieval | 0.857 | 0.766 |
| noisy-natural-q07 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.736 | 0.700 |
| noisy-natural-q08 | compiled | query_explicitly_requests_conflict_or_version_resolution | 0.632 | 0.727 |
| noisy-natural-q09 | compiled | noisy_multi_stage_plan_requires_citation_bound_units | 0.704 | 0.857 |
| noisy-natural-q10 | rag | untargeted_noisy_development_query_prefers_plain_retrieval | 0.386 | 0.486 |
| noisy-natural-q11 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.761 | 0.726 |
| noisy-natural-q12 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.786 | 0.737 |
| noisy-natural-q13 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.736 | 0.700 |
| noisy-natural-q14 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.736 | 0.700 |
| noisy-natural-q15 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.786 | 0.700 |
| noisy-natural-q16 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.786 | 0.648 |
| noisy-natural-q17 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.736 | 0.700 |
| noisy-natural-q18 | compiled | query_explicitly_requests_conflict_or_version_resolution | 0.752 | 0.752 |
| noisy-natural-q19 | rag | policy_like_clear_context_prefers_plain_retrieval | 0.786 | 0.700 |
| noisy-natural-q20 | compiled | noisy_multi_stage_plan_requires_citation_bound_units | 0.675 | 0.680 |
