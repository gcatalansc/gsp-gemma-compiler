# Reglas De Provenance

Todo frame compilado debe incluir soporte de provenance.

La provenance de frames debe apuntar a evidence IDs o referencias de fuente inspeccionables.

Un CompilationBundle con frames sin soporte de provenance debe fallar la guarda contractual.

Los items de EvidenceBundle deben incluir URI de fuente, chunk ID, span de texto y puntajes de retrieval.

Las citas obligatorias de TaskProjectionBundle deben venir de evidencia validada.

Los reportes de traza deben hacer auditable la provenance enlazando evidencia recuperada con contexto compilado.
