# ADR-17: Migration And Rollback Control

## Decision

The deployment controller treats migration completion as a dependency of traffic promotion. Rollback uses the previous application image plus a forward-compatible database repair; destructive down-migrations are prohibited. The controller must expose the migration identifier and rollback eligibility as machine-readable release state.

## Trade-offs

Forward-compatible repair takes longer to prepare but avoids deleting customer records. Manual database restoration is reserved for disaster recovery and requires the database owner and security lead. This ADR does not prove multi-region recovery because no cross-region exercise is recorded.

