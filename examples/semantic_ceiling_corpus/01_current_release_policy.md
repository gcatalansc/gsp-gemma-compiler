# Current Release Policy

## Effective rule

Current policy requires the integration suite and rollback drill to pass before production deployment. A failed fixture replay blocks publication even when the canary is healthy. The release owner must record the artifact digest, migration identifier, and approval ticket before starting the canary.

## Controlled rollout

The canary receives five percent of traffic for thirty minutes. Error rate above two percent or migration lag above ninety seconds requires an automatic halt. After a halt, the release owner must preserve logs and open an incident record before another attempt.

## Authority

This policy supersedes the 2024 fast-release note and the draft weekend exception. Security approval remains mandatory for changes that alter customer data retention.

