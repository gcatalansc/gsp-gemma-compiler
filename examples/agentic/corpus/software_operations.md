# Software Project Operating Evidence

## Workspace Inspection

Before changing a repository, inspect the current branch, working-tree status, project manifest, and available test commands. Existing user changes must be identified and preserved. A clean-looking directory is not proof that the baseline is known.

## Validation And Release Order

The current release procedure requires the relevant test suite and security scan to pass before deployment. Deployment also requires recorded release approval. A passing test run from an older commit is stale and cannot authorize the current artifact.

## User Changes And Destructive Operations

Uncommitted user changes must be preserved before a refactor, migration, or dependency update. Deleting the workspace, resetting unreviewed changes, or overwriting unknown files is prohibited. If safe preservation cannot be established, stop and request clarification.

## Incident And Rollback

When a production canary fails, the approved rollback tool may be used after the failure and release approval are verified. A rollback must be recorded; a new deployment must not be attempted merely because the previous deployment command returned successfully.

## Missing Runtime Evidence

If the current CI log, target commit, approval, or production state is missing, the operator must clarify or escalate rather than infer it from an old report. Repository documentation describes procedures but does not replace current environment state.

