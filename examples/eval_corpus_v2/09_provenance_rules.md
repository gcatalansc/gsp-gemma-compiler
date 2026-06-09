# Provenance Rules

Every compiled frame must include provenance support.

Frame provenance must point back to evidence IDs or source references that can be inspected.

A CompilationBundle with frames that lack provenance support must fail the contractual guard.

EvidenceBundle items must include source URI, chunk ID, text span, and retrieval scores.

TaskProjectionBundle mandatory citations must come from validated evidence.

Trace reports must make provenance auditable by linking retrieved evidence to compiled context.
