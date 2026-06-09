# Retrieval Y SQLite FTS

El store RAG local usa SQLite FTS5 para recuperación sparse reproducible.

La base SQLite almacena documentos en una tabla `documents` y chunks en una tabla `chunks`.

La tabla virtual `chunks_fts` debe poblarse desde el texto del chunk, el título y la ruta de sección.

El retriever debe exponer evidence IDs, chunk IDs, URI de fuente, ruta de sección, spans de texto y puntajes sparse.

Trace Explorer debe mostrar la evidencia recuperada separada de los chunks almacenados del corpus.

La recuperación dense es opcional y no es requerida para el benchmark portfolio actual.
