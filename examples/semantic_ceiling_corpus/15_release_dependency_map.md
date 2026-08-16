# Release Dependency Map

## Required order

The immutable artifact digest is produced before schema compatibility is checked. Schema compatibility precedes the integration suite. The rollback drill and recorded approval both depend on a successful integration result. Canary deployment starts only after those controls pass. Traffic promotion depends on completed migration state and an accepted canary window.

## Non-dependencies

Dashboard styling, release-note publication, and a vendor status page are not release gates. They may improve communication but cannot substitute for a failed fixture replay, missing rollback evidence, or incomplete migration state.
