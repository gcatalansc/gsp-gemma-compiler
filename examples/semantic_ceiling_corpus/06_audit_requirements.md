# Release Audit Requirements

## Required evidence

An auditor must be able to connect the approval ticket, artifact digest, migration identifier, integration result, rollback drill, canary metrics, and incident record. Each item must include a timestamp and responsible owner. Missing evidence must be reported as a gap rather than inferred from a successful deployment.

## Acceptance

The release is auditable when every required item is present and the current policy version is recorded. A screenshot without machine-readable identifiers is supporting context, not authoritative proof. Audit completion does not establish multi-region resilience or disaster-recovery readiness.

