# PS5 Latency Profiler

A research tool for reproducible console-internal input-to-frame latency measurement on personally owned PS5 hardware. Primary target: PS5 firmware 13.60; first application: a controlled homebrew scene; later, offline GTA VI and other games. No HDMI capture or television timing is required for the primary metric. A display may remain connected to preserve the video mode.

**Status:** bootstrap; synthetic host-side validation only. No PS5 payload, hardware measurements, or verified game-specific findings yet.

## Start here

Requirements: Python 3.11+ and Git; Make is optional. No external Python dependencies.

    make check
    python3 -m profiler simulate --output runs/demo.json --trials 100 --seed 42
    python3 -m profiler validate runs/demo.json
    python3 -m profiler summarize runs/demo.json

The simulation is an intentionally simplified model, not an emulator or a prediction of real latency. v1 accepts synthetic traces only. Summary quantiles are observed-only; timeout/invalid fractions are always reported. Output files are published atomically without overwriting existing evidence; for another run choose a new --output. Requires a local filesystem supporting hard links; an abrupt kill may leave a hidden temporary file, not a partially published target.

## Agent entry points

- [AGENTS.md](AGENTS.md): operating rules and definition of done.
- [Roadmap](docs/ROADMAP.md): ordered tasks, dependencies, and gates.
- [Architecture](docs/ARCHITECTURE.md): interfaces and measurement boundaries.
- [Measurement protocol](docs/MEASUREMENT.md): methodology, uncertainty, calibration.
- [Trace format](docs/TRACE.md): machine-readable evidence contract.
- [Hardware runbook](docs/HARDWARE.md): physical validation and recovery.
- [Research sources](docs/SOURCES.md): upstream evidence and licensing restrictions.
- [Research state](research/STATUS.md): durable handoff.

Use GitHub issues for task ownership and PRs for changes; use the roadmap and status file to resume after a context reset. Never report synthetic results as physical evidence.

## Scope

Read-only observation and bounded input in offline, authorized environments. No firmware modification, account access, DRM bypass, online gameplay automation, proprietary SDK/game redistribution, or automatic deployment to physical hardware. Hardware support is an explicit, independently validated milestone.

Licensing of original project code is intentionally left for the owner to decide. External code may not be copied until its license and provenance have been reviewed.
