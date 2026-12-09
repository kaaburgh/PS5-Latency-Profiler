# Hardware runbook (not yet implemented)

Target research device: personally owned PS5 on firmware 13.60, exact model and build to be recorded locally. A connected display can remain in place; do not include external capture latency in the primary metric.

## Authorization boundary
Before each physical session the owner approves a specific reviewed artifact hash, target, allowed capabilities and duration. Explicit hardware mode must never be the default. Do not run physical actions from public CI or expose the console service to the internet. Use a private LAN; keep addresses and credentials out of Git.

The first sessions are run and reported manually by the owner. Their results are not encoded as traces in the v1 format, and agents do not produce or edit them. Automated acquisition and a hardware trace schema wait for an ADR that supersedes docs/adr/0002-synthetic-only-traces.md.

## First physical session
- Verify target, firmware, adapter capability and artifact hash. Unknown firmware -> refuse.
- Start with controlled homebrew, not GTA VI. Verify neutral controller and user recovery path, then run one short bounded observation-only trial.
- Acquire exclusive session lock; require heartbeat/deadline and emergency stop. Always release resources and neutralize virtual input on cancellation, timeout, network loss or normal exit; establish behavior on process crash before unattended experiments.
- Check timebase, frame IDs, sampling bounds, lost-event counters, runtime and frame pacing. Save manifest, raw trace, logs, hashes and summary locally; export sanitized evidence only.
- Stop on crashes, unexpected menu changes, account/network prompts, uncertain target identity or timing anomalies. Never retry a crash blindly or change firmware. Restore normal physical controller operation and obtain owner confirmation if needed.

No actual payload or transport is shipped yet. A mock must pass cleanup and disconnect tests before any hardware run; a real runbook must document verified recovery for the selected adapter.
