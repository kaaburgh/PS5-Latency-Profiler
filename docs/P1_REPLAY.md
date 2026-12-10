# P1 replay and acceptance (synthetic only)

Implements C1-R04–R10/R16 at merged C1 e19ca4cfe4e43531b462066dafc7bf4f444923e3 (unchanged on base 1151618). No shared C1 signature, trace schema, golden or hardware gate changes. P2 imports the factory/projector interfaces only after integration; its independent tests use doubles.

## Fixture format

Run from the root:

    python3 -m profiler replay tests/fixtures/replay-observed.json --output runs/replay.json
    python3 -m profiler validate runs/replay.json
    python3 -m profiler summarize runs/replay.json

The input is a distinct, synthetic-only fixture format (schema_version=1, origin=synthetic, clock=synthetic_ns, config=existing v1 config, trials=array). Each trial includes trial_id, stimulus (control/x/y or button), stimulus_at_ns, deadline_ns, applied_ns, neutralized=true (explicit synthetic reset assertion), baseline, samples. Sample contains trial_id, sample_id, frame_id, t_ns, status, payload_hex (lowercase even-length hex; missing/overwritten require empty bytes and null frame ID). A fixture records only actual synthetic attempts, not planned-but-unattempted trials. All sample records are consumed in order; trailing samples after terminal, invalid baseline, unrepresentable fault or continuation after broken continuity reject the recording, leave source untouched, and produce no v1 output. The CLI writes atomically without overwrite. Raw source remains the evidence; diagnostics are returned on stdout (capture locally if desired). Timeout closure is explicit at the fixture deadline after all supplied acquisitions.

The reference detector uses a five-byte synthetic payload: big-endian signed 16-bit x/y in [-1000,1000], followed by an unrelated unsigned byte. Independent baseline must have x=y=0. Target is exact requested stick vector or face-button ordinal (Cross=1, Circle=2, Square=3, Triangle=4; y=0). Other valid signals are negative controls, malformed content is ambiguous. Nuisance alone is not target motion. This is not a real image/camera detector. No claim about physical sampling or true latency.

## Semantics

Session tracks sample IDs contiguous from the first positive ID, strictly increasing acquisition timestamps, normalized nondecreasing frame IDs with byte-identical duplicates only; no wrap normalization (reject backwards). Gap checks are intra-trial, not across neutral intervals. Broken continuity disallows another preparation. Ambiguous content with intact continuity can be followed by a fresh baseline. C1-R09 timeout with last negative up to one max gap before deadline retains last-negative/tail diagnostics; do not claim censoring through an unsampled tail. The projector is single owner of v1 conversion and rejects nonzero loss, unrecordable attempts, malformed report/config/results. No trace for an empty valid report; unattempted IDs are separate report data, not v1 attempts. Replay asserts fixture reset, never performs cleanup.

Acceptance tests cover known transitions, opposite direction, unrelated motion, repeat frame IDs, malformed content, missing/overwritten sample, sequence and timing gaps, out-of-window/same-tick/unknown faults, baseline and cross-trial ownership, timeout boundaries, button vocabulary, invalid projection, CLI determinism and no overwrite. Run make check offline. No runtime PS5 claim.
