# C1 acceptance criteria (contract only)

Evidence: synthetic. This contract does not implement a detector, scheduler, adapter or capture path.

- Shared Python signatures and immutable value records for replay/detector (P1) and session/backend (P2) must import under Python 3.11+ with no dependencies.
- Define sample/trial ownership, sample and normalized frame identities, continuity and freshness, explicit detector decisions, deadline/cancellation and neutral cleanup semantics.
- Demonstrate a synthetic observed, timeout and invalid v1 trial via public result records and the existing validator; rejection of a wrong trial, stale or duplicate sample, and out-of-window observations is specified for the downstream implementations.
- Freeze interfaces in a contract-only PR; no changes to trace.py, schema v1, model golden or hardware gate. Integration owner records merged C1 revision after review.
- Review follow-up: freeze explicit stick and button stimulus types, typed known non-application and deadline exceptions, P1-owned observation and v1 projection protocols, and one bounded-gap TIMEOUT rule with explicit censoring limitations.
- Number normative rules for downstream conformance tests; link the contract from AGENTS.md.
- Re-review follow-up: distinguish an unrecordable post-application observer fault from a representable terminal observation and from pre-application rejection; preserve the fault timestamp or explicit absence, never substitute discovery time. Downstream P2 tests must verify no v1 projection, failure status and cleanup on observer exceptions.
- Run make check with no console, network or proprietary assets.
