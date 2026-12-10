# P2 acceptance (synthetic only)

Implement merged C1 R02–R03/R11–R15: deterministic fake clock/backend, exclusive shared lease, bounded schedule, cancellation and neutral cleanup. P1-owned observer protocol is injected and tested with scripted doubles, not reimplemented. Account for all specified IDs; preserve unrecordable attempts without invented terminal timestamps. No network or physical backend. Acceptance includes failure/cleanup, deadline boundaries, cancellation, repeatability and make check.
