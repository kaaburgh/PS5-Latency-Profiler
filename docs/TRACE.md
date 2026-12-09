# Trace contract v1 (synthetic only)

Pre-merge bootstrap contract. v1 accepts only synthetic data. A hardware schema requires a separately reviewed version with exact build, adapter/detector provenance, clock calibration, stimulus path, sample identity, observation endpoint and raw correlation evidence. It is deferred until after the owner's first manual hardware report (docs/adr/0002-synthetic-only-traces.md). A label is not authentication.

Strict JSON envelope: schema_version=1 (integer), origin="synthetic", clock="synthetic_ns", config, dropped_events (integer, exactly zero), trials (nonempty array). Unknown fields and duplicate JSON keys are rejected.

Config fields: seed (integer); fps_cap (positive integer or null for uncapped); refresh_millihz (positive integer, nominal rounded millihertz, e.g. 59940 or 119880; not instantaneous VRR rate); max_sample_gap_ns (positive integer, declared before trial); target, firmware, model, output_mode, observer, revision (nonempty strings); vrr/hdr (bool). Simulator CLI retains integer fps and refresh-hz arguments and emits their corresponding metadata. Actual refresh observations are a future hardware field.

Each trial: unique positive integer trial_id, outcome, events (exactly two). First event: kind="stimulus_applied", t_ns. Terminal event:
- observed: kind="frame_observed", t_ns, frame_id, previous_negative_ns.
- timeout: kind="timeout", t_ns. Deadline without detection; synthetic fixtures represent right-censoring only when observation was valid through the deadline.
- invalid: kind="invalid", t_ns, reason (ambiguous, missing_frame, stale_sample, other). Not a censored success; exclude from latency quantiles but retain in counts.
All timestamps are nonnegative integer ns; stimulus and terminal timestamps strictly increase within and across trials. Frame IDs are nonnegative integers strictly increasing across observed trials. Negative sample must follow the preceding trial's terminal event (if any), precede the current positive observation, and be within max_sample_gap_ns of it. A fresh pre-stimulus sample is valid. These are structural checks, not proof of actual frame freshness; P1 must validate sample ownership/identity, missing frames and detector behavior before hardware schema work. Optional intermediate events require versioned extension.

## Summary keys

origin, clock, attempted, observed, timeouts, invalid, observed_fraction, timeout_fraction, invalid_fraction (fractions of attempted trials, 0..1), all_attempts_observed (bool), quantile_population="observed_only", observed_only_upper_latency_ns, observed_only_lower_bound_ns (objects with p50/p95/p99), observed_only_mean_sample_interval_ns (integer floor of mean U-L, or null). Nearest rank uses integer percentiles 1..100; null for an empty observed population. Upper U-stimulus; lower max(0,L-stimulus). These are bounds conditional on detection, not percentiles over attempted stimuli. Do not infer A/B improvement from these alone when detection rates differ or there is censoring/invalidity; predeclare handling and compare detection rates, or use a reviewed censoring-aware estimator. all_attempts_observed is not by itself proof of comparability.

## Simulator reproducibility

model-v2 uses the revised pre-merge envelope and fresh-baseline spacing. The canonical SHA-256 golden for simulate(10,42) serializes UTF-8 JSON with sorted keys and separators (",",":"). Any intentional change to its digest requires a revision bump and documented model change; never simply update a golden to make CI green.

Raw captures are local by default. Future binary/NDJSON acquisition requires loss accounting and lossless conversion or a new version. Hardware provenance, timestamps, invalidity and correlation are not established by this synthetic contract.
