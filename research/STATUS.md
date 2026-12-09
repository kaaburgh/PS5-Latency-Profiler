# Research status index

Updated 2026-12-09. Bootstrap/synthetic only. Actual task status lives in research/tasks/<task-id>.json and linked issue/PR. The integration owner maintains this index; individual agents must not edit it for routine handoffs.

- P0: PR #1; see its current head checks and review.
- C1: contract-first subtask of issue #2, after P0; P3 (#4) independent after P0.
- P1 (#2), P2 (#3): wait for merged C1.
- P4–P8 (#5–#9): see roadmap dependency gates. No physical access or hardware evidence.

Known unknowns: actual 13.60 observer endpoint and clock domain; frame identity/capture freshness; virtual input application vs game read; observer overhead; SDK compatibility/licensing; recovery. No game-specific latency attribution measured.

See docs/AGENT_WORKFLOW.md for claim, merge and JSON handoff format. Preserve failed experiments; raw data stays local by default.
