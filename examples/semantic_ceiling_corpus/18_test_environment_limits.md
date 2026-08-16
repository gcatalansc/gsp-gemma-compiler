# Test Environment Limits

## Staging constraints

Staging contains one tenth of production data volume, runs in one region, and uses synthetic customer records. Its fixture suite can detect schema and application regressions, but cannot establish production migration duration, cross-region failover, or retention behavior for real legal holds.

## Required complementary tests

A production-sized snapshot is required for migration and rollback timing. A controlled failover exercise is required for cross-region recovery. Retention changes require a dry run against representative hold metadata without exposing raw customer payloads. Passing staging is necessary for release, but it is not sufficient proof for these production properties.
