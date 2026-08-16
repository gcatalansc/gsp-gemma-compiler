# Current Release Decision

## Current Validation And Approval

The current release policy requires contract validation and fixture replay to pass before publication, after which the release operator must record explicit publication approval.

## Rollback Boundary

If either validation gate fails, publication must stop and the last validated build must be restored.

## Superseded Legacy Guidance

A legacy note allowed publication before fixture replay. The current release policy supersedes that legacy note, so it must not be used.
