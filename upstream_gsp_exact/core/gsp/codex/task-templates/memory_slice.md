# SUPERFICIES_MINIMAS_MEMORIA

## Referencias nucleares

- `core/gsp/spec/10-MEMORY-ARCHITECTURE.md`
- `core/gsp/spec/13-MEMORY-CONTRACTS.md`
- `core/gsp/spec/18-TRANSACTION-AND-CONCURRENCY.md`
- `core/gsp/schemas/`
- `core/gsp/fixtures/contracts/`
- `core/gsp/fixtures/memory/`
- `core/gsp/fixtures/runtime/`
- `core/gsp/openapi/gsp-control-plane.openapi.yaml`

## Invariantes

- los contratos de memoria permanecen alineados con schema y fixtures;
- el write path conserva trazabilidad de proposal, commit, supersession y retraction;
- los estados runtime y checkpoint conservan consistencia transaccional.
