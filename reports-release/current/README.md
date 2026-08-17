# Evidencia Congelada 0.2

Este directorio conserva la evidencia compacta de benchmark y verificación
producida por RC2, que es la base algorítmica inalterada de `v0.2.0`.

- `semantic_heldout_benchmark.json`: agregado semántico held-out.
- `agentic_metrics_compact.json`: agregado agéntico experimental.
- `REPORT_*.md`: interpretación auditable de ambas pistas.
- `release_manifest.json`: linaje original RC2, incluido su commit fuente.
- `release_verification.json`: gates ejecutados para ese congelamiento.
- `distribution_audit.json`: auditoría de los binarios RC2.

Los wheel/sdist finales se publican como activos de GitHub Release y no se
versionan en Git. Los experimentos anteriores están fuera del checkout, bajo el
archivo local `_research_archive`, con manifiestos SHA256. Los valores vigentes
y sus límites están resumidos en [`docs/CURRENT_RESULTS.md`](../../docs/CURRENT_RESULTS.md).
