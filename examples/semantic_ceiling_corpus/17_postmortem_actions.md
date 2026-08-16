# Release 7.8 Postmortem Actions

## Priorities

Priority zero is to enforce evidence preservation before any retry. Priority one adds migration idempotency tests, validates the active schema name, and rehearses rollback on a production-sized snapshot. Priority two adds automatic detection of superseded release instructions. Dashboard color changes are presentation work and do not mitigate the incident cause.

## Completion evidence

Each action needs an owner, due date, linked code or policy change, and an acceptance result. The idempotency action passes only when a repeated migration leaves one correct state. The schema action passes against the active production schema. The rollback action passes only after read and write verification on the restored snapshot.
