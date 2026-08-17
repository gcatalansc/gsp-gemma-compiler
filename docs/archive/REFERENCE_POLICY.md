> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Reference Policy

## Purpose

Internal package documentation must not encode package-revision labels.

Revision traceability belongs to:

- the external ZIP filename;
- external audit reports;
- external closure matrices;
- external delivery notes.

Normative files inside the package must use stable names such as:

```text
current package
canonical upstream package
upstream_gsp_exact/
```

They must not refer to package-specific correction labels.

## Rationale

Updating revision labels manually is fragile. A mistyped or stale label can make a package appear inconsistent even when contracts, schemas, fixtures and hashes are correct.

Eliminating internal revision labels prevents this class of recurrence.

## Scope

This policy applies to active package files, including:

- `README.md`
- `MANIFEST.md`
- `AGENTS.md`
- `CODEX_HANDOFF.md`
- `docs/**/*.md`
- `prompts/**/*.md`
- `skills/**/*.md`
- `harnesses/**/*.md`
- `mcp/**/*.md`

It does not alter the external artifact name used for delivery.

## Enforcement

A package is non-compliant if active documentation contains package-revision labels.

A package remains compliant if it references stable upstream paths or contract names.
