# P1 acceptance (synthetic only)

Implement the merged C1 R04–R10 and R16 without altering shared signatures. Deterministic reference detector and recorded synthetic fixture replay, explicit sample continuity and ownership, observed/timeout/invalid outcomes and diagnostics; malformed inputs and unrecordable failures cannot publish a trace. CLI replay must preserve existing output files. Tests cover controls, frame identity, gap boundaries, timeout tail, cross-trial freshness and loss. Run make check offline.
