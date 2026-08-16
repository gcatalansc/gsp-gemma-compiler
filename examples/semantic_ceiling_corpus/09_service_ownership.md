# Service Ownership And Escalation

## Decision rights

The release owner controls traffic promotion and records the release decision. The database owner approves migration repairs and confirms schema compatibility. The security lead controls exceptions that affect retention, access, or customer-data exposure. The incident commander coordinates an active incident and owns the closure decision, but cannot approve an exception that they requested.

## Handoffs

Every handoff must identify the responsible owner, the decision requested, and the supporting ticket. If a forward-compatible repair cannot preserve customer records, the release owner must stop the rollout and escalate jointly to the database owner and security lead. Verbal approval is not durable evidence and must be entered in the incident or change record before execution.
