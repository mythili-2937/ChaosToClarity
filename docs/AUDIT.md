# Security monitoring and audit integrity

Both account security events and administrative changes are covered. The monitor polls every five seconds while visible and unpaused. It shows the last 15 minutes, the latest 25 event labels and the current retry-exhausted mail count. Pausing updates leaves event collection running. Monitoring alone does not renew an idle session. This is near-real-time polling. Network outages and hidden tabs delay updates. Automated full verification runs about once a minute while live, and the Verify button checks immediately. Use the CLI for unattended checks.

## Trust boundary

The first start seals existing records as a baseline. Earlier changes cannot be detected. Event insertion, HMAC-SHA256 commitments and the authenticated sequence head share a database transaction. A serialized head links both streams. A consistent snapshot checks linkage, record contents, counts and authorized retirements. Normal expiry (30 days for account events and 90 for admin actions) and account deletion remove eligible event bodies. Authenticated retirement proofs, sequence numbers, source categories and opaque commitments remain indefinitely. Plan storage and scan capacity accordingly. Full checks scale with lifetime event count.

A database-only change to an event or chain can be detected. This is not immutable storage. Anyone with both signing key and database access can forge records. Restoring an entire earlier database state can pass an internal check. Keep independent checkpoints outside the database and app host. Checkpoints cannot cover activity after their creation. Preserve the original signing key. Changing keys without a migration can block writes and invalidate verification.

## Operational verification

Run in the same private configuration as the initialized server.

```sh
python -m backend.verify_audit > first.json
python -m backend.verify_audit --checkpoint first.json > next.json
```

Only promote a new checkpoint after a zero exit code and valid report. Archive each in separate access-controlled, append-only storage. Schedule checks with your operations platform and alert on any nonzero exit or missing run. No external scheduler or off-site storage is provisioned by this ZIP.

On a mismatch, preserve the database and previous checkpoints, restrict writes, check key selection and investigate against a trusted backup. Do not rebuild the audit tables or overwrite the last trusted checkpoint. If the head cannot be authenticated, event-writing requests can fail closed. The CLI can inspect the database independently of sign-in.
