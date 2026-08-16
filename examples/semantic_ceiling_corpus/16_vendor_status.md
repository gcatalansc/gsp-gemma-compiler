# External Queue Vendor Operations

## Local control thresholds

Vendor queue latency above eighty seconds is a warning. The release controller pauses promotion when latency exceeds one hundred and twenty seconds for five consecutive minutes and the vendor acknowledges an active incident. A local migration-lag or error-rate threshold can halt the canary independently of vendor status.

## Evidence authority

The vendor status page is advisory and may lag local telemetry. The incident record must preserve local queue measurements, the vendor incident identifier, and observation timestamps. A green vendor page does not override local release controls. If the vendor is unavailable, the approved local fallback may process existing messages but must not accept new high-risk migrations.
