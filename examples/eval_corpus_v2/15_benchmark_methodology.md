# Benchmark Methodology

The benchmark must compare raw, rag, and compiled modes for the same question set.

Raw mode receives retrieved text without structured evidence IDs.

RAG mode receives retrieved text with evidence IDs.

Compiled mode receives the TaskProjectionBundle context rather than full raw paragraphs.

Benchmark reports must include citation validity, unsupported claim rate, context compression ratio, contradiction cluster count, latency, and valid JSON rate.

Category-level metrics should be reported for direct, multi-hop, contradiction, insufficient evidence, negative constraint, and version conflict questions.
