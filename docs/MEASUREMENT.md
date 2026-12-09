# Measurement protocol (proposed, uncalibrated)

## Primary estimand
Virtual stimulus applied to first detected corresponding image change at a specified internal observation point. Record last negative sample L and first positive observation U; the crossing is bounded by (L,U] only if the detector and sampling assumptions hold. Report U minus stimulus as observation latency, alongside max(0,L-stimulus) and interval width. Do not call it exact input-to-display latency. Missing/ambiguous frames or overwritten buffers invalidate the trial. A timeout is right-censored only when valid observation continued through a known deadline. A stale baseline or sampling gap is not a successful detection. The synthetic v1 schema checks bounded sample gaps; hardware freshness and sample ownership require calibration and a separately reviewed hardware schema. Timestamp acquisition time and detection completion separately when hardware support is implemented.

## Calibration before games
1. Controlled host fixtures: known timing, irregular sampling, duplicate frames, missing frames, wraparound, unrelated motion and detector noise.
2. Controlled homebrew renders a high-contrast encoded frame ID and responds deterministically to an input transition. Log its own input-read and render/flip events in the same clock domain.
3. Cross-check frame identity and buffer observation against the homebrew markers. Verify ordering, clock resolution/drift, observer polling jitter, and 60/120 Hz behavior. Do not equate ring-slot updates with scan-out.
4. Measure observer effect: randomized interleaved A/A and instrumentation on/off blocks. Record CPU/GPU/frame pacing impact and any lost events. A provisional acceptance goal is median overhead <=1 ms and no material frame-pacing change; if unmet quantify the bias and revise the gate with evidence.
5. Only after calibration use an offline game with a repeatable scene. Start with camera step and stable region; use direction-specific detection and negative-control trials. Natural animation, TAA, weather, auto-exposure and camera drift can trigger false positives.

## Experimental design
Record console model, exact firmware, game/homebrew build, output mode and refresh rate, VRR/HDR, FPS cap, controller path, detector version, observer cadence, seed, scenario, code revision and adapter version. Keep HDMI configuration fixed; HDMI capture is not part of the metric. Separate physical-controller experiments from virtual injection.

Use randomized phase relative to refresh, non-overlapping trials, neutral reset and warm-up. Start with >=100 attempts per condition, >=3 interleaved blocks for comparisons. Report attempted/observed/timeout/invalid counts and fractions, observed-only p50/p95/p99 (nearest rank in v1), interval widths, frame-time distribution and raw traces. These conditional quantiles are not all-attempt percentiles. Do not conclude an A/B latency improvement from them when detection rates differ or censoring/invalidity is not handled by a reviewed method. For p99, 100 trials is only exploratory; use substantially larger samples and uncertainty intervals. For A/B comparisons, use paired or block bootstrap CIs when implemented, not an IID assumption across autocorrelated trials. Predeclare exclusions and retain failed attempts.

## Evidence gates
Synthetic -> controlled homebrew on hardware -> calibrated observer -> offline game baseline -> internal stage tracing. Each gate requires raw data, reproduction instructions, measured overhead and a reviewer. Unknown stages remain unknown. Do not infer exact scan-out or photon timing unless independently verified.
