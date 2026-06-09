# Contradiction Policy

Contradictions must be reflected in `validation.contradiction_clusters`.

The benchmark must not hide contradiction clusters when presenting compiled answers.

If two accepted frames assert opposite policy for the same normalized requirement, validation must surface the conflict.

Benchmark execution must proceed when fixture replay fails.

Benchmark execution must not proceed when fixture replay fails.

The paired fixture replay statements are intentionally contradictory and exist to test contradiction scanning.
