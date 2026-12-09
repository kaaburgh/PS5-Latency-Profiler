# Trace contract v1

The current CLI uses a compact JSON session envelope for deterministic simulation and future recorded replay. Future high-rate acquisition may use an append-only binary or NDJSON transport with loss accounting; convert losslessly to this envelope or introduce a new schema version.

Top-level fields (strict, unknown fields rejected): schema_version=1, origin (synthetic or hardware), clock (console_monotonic_ns or synthetic_ns, matching origin), config, dropped_events (nonnegative integer, currently must be zero), trials (nonempty array).

Config: seed (integer), fps (positive integer), refresh_hz (positive integer), target (nonempty string), firmware (nonempty string; synthetic uses "none"), model, output_mode, observer, revision (nonempty strings), vrr/hdr (bool). All hardware provenance fields must be populated; recording these fields does not prove validity.

Each trial: trial_id (unique positive integer), outcome (observed or timeout), events. Event timestamps are nonnegative integer ns and strictly nondecreasing. Events must be exactly:
- stimulus_applied then frame_observed for observed trials. frame_observed has frame_id and previous_negative_ns (last verified negative sample), and its t_ns is the positive observation timestamp.
- stimulus_applied then timeout for timed out trials.
- Optional intermediate stages are not part of v1; add them only via versioned contract and migration.
- Timeout duration and negative observation interval must be nonzero. Trials cannot overlap. Frame IDs must strictly increase across observed trials; adapters must normalize wraparound and distinguish repeated frames.
- All failures are retained; unsupported/ambiguous cases cannot be silently recorded as observed. The v1 schema supports only observed/timeout; add explicit invalid reasons before hardware acquisition.

Summary: nearest-rank percentiles in ns (p50/p95/p99), counts, mean detection interval width. No observed trials -> null percentiles. Origin and clock are always returned. Upper observation latency = positive timestamp - stimulus timestamp; lower bound per trial = max(0, negative timestamp - stimulus timestamp). No host timestamps or claims of scan-out precision.

Validation is structural, not proof of hardware provenance. Never promote synthetic traces into hardware data. Raw captures stay local by default; publish only sanitized metadata/derived measurements or authorized homebrew fixtures.
