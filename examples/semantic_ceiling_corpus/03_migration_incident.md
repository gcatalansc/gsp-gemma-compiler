# Migration Incident Review

## What happened

Release 7.8 entered canary after the integration suite passed, but the database migration lag reached one hundred and forty seconds. The controller halted the canary at minute twelve. The operator retried before preserving the first-attempt logs, which delayed diagnosis by forty minutes.

## Root causes and corrective actions

The migration lacked an idempotency check and the rollback command referenced an obsolete schema name. The team must add an idempotency test, validate the current schema name, and rehearse rollback against a production-sized snapshot. A retry is permitted only after the incident record links the preserved logs and a reviewer confirms the corrective checks.

