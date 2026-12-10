# PS5 Latency Profiler

A research tool for reproducible console-internal input-to-frame latency measurement on personally owned PS5 hardware. Primary target: PS5 firmware 13.60; first application: a controlled homebrew scene; later, offline GTA VI and other games. No HDMI capture or television timing is required for the primary metric. A display may remain connected to preserve the video mode.

**Status:** bootstrap; synthetic host-side validation only. No PS5 payload, hardware measurements, or verified game-specific findings yet.

## Start here

Requirements for development and the complete test suite: Python 3.11+, Git, and GNU Make (including the Makefile smoke regression). Individual CLI commands require only Python. No external Python dependencies.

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
- [Agent workflow](docs/AGENT_WORKFLOW.md): issue claims, leases, contract ownership, review and merge gates.
- [Architecture decision records](docs/adr/): accepted decisions and proposed changes, including the owner's synthetic-only trace gate.
- [Research index](research/STATUS.md): maintainer-owned task index.
- [Per-task handoffs](research/tasks/): machine-readable evidence and status files.

After a context reset, read the roadmap, the relevant research/tasks/<task-id>.json handoff and linked issue/PR, then check current main and active claims. Use GitHub issues for task ownership and PRs for changes. Do not edit the shared index during routine task handoffs. Never report synthetic results as physical evidence.

## Scope

Read-only observation and bounded input in offline, authorized environments. No firmware modification, account access, DRM bypass, online gameplay automation, proprietary SDK/game redistribution, or automatic deployment to physical hardware. Hardware support is an explicit, independently validated milestone.

## License

Copyright (C) 2026 PS5-Latency-Profiler contributors. Licensed under the GNU General Public License, version 3 or (at your option) any later version (SPDX: `GPL-3.0-or-later`); see [LICENSE](LICENSE) and [ADR 0003](docs/adr/0003-gpl-3-or-later.md). Third-party files, if any, keep their own license and notices. External code may not be copied until its license and provenance have been reviewed.
