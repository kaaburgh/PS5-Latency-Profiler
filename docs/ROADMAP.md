# Roadmap and dependency gates

Select the highest-priority ready task. A blocked hardware item must not stop independent host work. Each ID maps to an issue or a PR. See research/STATUS.md for the static index and research/tasks/ for per-task handoffs; do not duplicate results in task titles.

| ID | Priority | Deliverable | Depends on | Acceptance gate |
| --- | --- | --- | --- | --- |
| P0 | 0 | Bootstrap, host CLI, synthetic tests, CI | none | host matrix green; reviewer accepts contract |
| C1 | 1 | Shared replay/session contract freeze | P0 | reviewed contract PR; pin merged commit and API/fixture ownership; define sampling identity, freshness, cancellation, invalid and timeout semantics; no hardware |
| P1 | 1 | Recorded replay and deterministic detector fixtures | C1 | known transitions detected; false positives/negatives, duplicate/drop/irregular samples, timeout/invalid retained, fresh sample ownership verified; reproducible CLI |
| P2 | 2 | Backend/session interface and virtual device | C1 | deterministic fake clock, exclusive session, deadlines, cancellation, neutral cleanup incl. disconnect; no network default |
| P3 | 3 | SDK and upstream compatibility research | P0 | pinned sources/licenses and reproducible cross-build spike; no device access |
| P4 | 4 | Portable console core + controlled homebrew calibration target | P2,P3 | native tests and sanitizer pass; target builds; bounded trace ring, overflow accounting; no hardware claim |
| P5 | 5 | PS5 input/frame/flip observation adapters | P1,P3,P4 | ABI and capture semantics documented, mocks and artifact hashes; unsupported firmware refused |
| P6 | 6 | Authorized hardware calibration | P5 | homebrew frame ID correlation, observer overhead, clock/capture cadence, recovery verified; owner approval required; owner runs sessions and writes the first report manually; hardware trace schema deferred (ADR 0002) |
| P7 | 7 | Offline game baseline | P6 | repeatable scene, negative controls, raw evidence and interval statistics; no HDMI timing |
| P8 | 8 | Internal stage attribution and comparisons | P7 | correlated optional markers, controlled A/B, reproducible uncertainty; no unsupported causal claims |

Parallelism: C1 (shared contract) and P3 are independent after P0. P1/P2 start implementation against the same merged C1 revision, then work in separate worktrees. C1 is a subtask of P1 (issue #2); claim it separately as C1. Integration owner (repository owner or explicitly delegated maintainer) is responsible for shared contract changes and merge sequencing. P1 owns detector/replay; P2 owns session/lifecycle; neither changes the frozen shared contract without a separate reviewed contract PR. P6-P8 are deliberately gated; physical access is not assumed. See docs/AGENT_WORKFLOW.md.

Longer term: comparison across titles and video modes, analysis of frame pacing/latency trade-offs, optional independent external validation. Optimization is outside the initial measurement MVP.
