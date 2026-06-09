# Retrieval And SQLite FTS

The local RAG store uses SQLite FTS5 for reproducible sparse retrieval.

The SQLite database stores documents in a `documents` table and chunks in a `chunks` table.

The `chunks_fts` virtual table must be populated from chunk text, title, and section path.

The retriever must expose evidence IDs, chunk IDs, source URI, section path, text spans, and sparse scores.

The Trace Explorer must show retrieved evidence separately from stored corpus chunks.

Dense retrieval is optional and is not required for the current portfolio benchmark.
