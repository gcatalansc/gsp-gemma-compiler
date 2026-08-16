# Rollback Runbook

## Trigger and sequence

Trigger rollback when the canary error rate exceeds two percent, migration lag exceeds ninety seconds, or the health check loses two consecutive samples. First freeze traffic promotion. Then capture controller logs, migration state, and the artifact digest. Next restore the previous application image and run the forward-compatible database repair. Finally verify read and write checks before closing the incident.

## Stop conditions

Do not execute a destructive down-migration. If the repair cannot preserve customer records, stop and escalate to the database owner and security lead. A successful health check alone is insufficient to close the incident; read and write verification must also pass.

