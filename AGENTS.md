# Agent operating contract

Read README, docs/ROADMAP.md, docs/ARCHITECTURE.md, docs/MEASUREMENT.md, docs/AGENT_WORKFLOW.md, docs/TRACE.md and research/STATUS.md before selecting work. For C1/P1/P2 also read docs/C1_CONTRACT.md (normative rule IDs and ownership); P1/P2 use only the merged contract revision. Check open issues and PRs for overlap. These documents are the durable context, not chat history.

## Execution loop
1. Select the highest-priority unblocked roadmap item; claim its issue using the lease protocol in docs/AGENT_WORKFLOW.md. Work on a separate branch/worktree. Do not edit another agent's branch.
2. Write an observable acceptance criterion and a failing test or reproducible investigation before implementation. Prefer an adapter, fixture and test over a platform assumption.
3. Run make check. GNU Make is required for the full suite, including when invoking unittest directly; individual CLI commands need only Python. If Make is unavailable, report the environment blocker, run applicable focused tests, and do not claim the full suite passed. Run focused tests, including malformed input, timeouts and cleanup. No skipped required tests, weakened assertions or fabricated results.
4. Record commands, versions, commit IDs, artifacts, outcomes and remaining unknowns in the PR and its unique research/tasks/<task-id>.json handoff. Use evidence labels: synthetic, upstream-reported, hardware-observed, inferred, unknown. Separate facts from hypotheses.
5. Open a small PR; link its issue, tests, limitations and next unblocked item. Do not merge your own PR or declare CI green without actual check results. If blocked by hardware, document the exact experiment and continue independent host tasks.

## Constraints
- Host-only tests must run offline with no console, no proprietary binaries and no secrets.
- Physical actions require owner authorization per session, explicit target and firmware identity, exclusive lock, deadline and neutral-input cleanup. No automatic hardware job on push/PR; do not make a network call in the default path.
- Start with a controlled homebrew target. Offline owned game research is a later gate. Never modify firmware, persistence or account state. No arbitrary memory writes, DRM circumvention or online gameplay.
- Never download or execute unreviewed upstream binaries; pin revisions and hashes, check licenses, and isolate adapters. Do not copy restricted source; document independently derived interfaces and provenance.
- Project code is GPL-3.0-or-later (docs/adr/0003-gpl-3-or-later.md). Incorporate external code only under a GPL-3.0-compatible license, with pinned revision, provenance and its exact license and notices (never relabel it GPL-3.0-or-later); compatibility alone is not approval. Project policy: do not commit or publish SDK-linked target binaries without a separate owner decision; conveying one triggers GPLv3 section 6 source obligations (ADR 0003).
- Traces are synthetic-only (docs/adr/0002-synthetic-only-traces.md). Do not add or re-enable a hardware origin or clock, a hardware schema version, or code that writes hardware-labelled traces. The first hardware report is written manually by the owner; only a new owner-approved ADR reopens this.
- All latency timestamps originate from one calibrated console monotonic clock in hardware mode. Do not substitute host arrival time. Distinguish frame availability, observation, flip and scan-out.
- Preserve failed/timeout trials and measurement uncertainty. No hidden filtering. No destructive changes to raw evidence.
- Keep CI least privilege. Do not expose LAN addresses, account identifiers, dumps, secrets, or game assets in public artifacts.
- Do not silently relax gates or change measurement definitions. Record material decisions in an ADR; ask the owner only for irreversible changes, permissions, or physical actions.

## Done
Acceptance criteria met; automated tests and CI results recorded; provenance and assumptions documented; negative paths tested; no hardware claim without hardware evidence. Update your per-task handoff; only the integration owner updates shared index or roadmap when a gate changes. If a change requires hardware, report host-tested / hardware-unverified explicitly.
