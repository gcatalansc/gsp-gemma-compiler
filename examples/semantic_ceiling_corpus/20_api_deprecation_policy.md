# Current API Deprecation Policy

## Supported versions

API version one is removed from production on September 1. Version two remains read-only until December 31. Version three is the supported read and write interface. Client migration requires a compatibility report, successful integration tests against version three, and a rollback plan that preserves writes made after cutover.

## Superseded fallback

The legacy runbook recommended re-enabling version one after a failed client migration. That fallback is superseded and prohibited because version one cannot preserve version-three writes. Rollback must keep version three authoritative, stop new client writes, reconcile queued requests, and restore the previous compatible client.
