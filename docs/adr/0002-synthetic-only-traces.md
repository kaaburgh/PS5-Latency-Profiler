# ADR 0002: Synthetic-only traces until the owner's first manual hardware report

Status: accepted by the owner, 2026-12-09.

Context: schema v1 cannot carry the provenance a hardware measurement needs (exact build, adapter and detector revision, clock calibration, stimulus path, sample identity, correlation evidence). A structural validator cannot authenticate a label. If the format accepts `origin="hardware"`, a synthetic or edited trace can be presented as hardware evidence, by mistake or by an agent. There is no hardware backend yet, and the first PS5 sessions will be run by hand.

Decision:
- Trace schemas accept only `origin="synthetic"` and `clock="synthetic_ns"`. This holds for v1 and for any later schema version until an ADR supersedes this one.
- The owner runs the first PS5 sessions (P6) manually and writes the first hardware report by hand. That report is not encoded as a trace in this format, and agents do not produce or edit it.
- After that report, the owner reopens three questions in a new ADR: what to automate; a hardware trace schema; and a protocol against substituting synthetic or edited data for hardware data (who or what produces raw captures, how they are hashed and recorded, and how agents are kept from writing hardware-labelled data).
- Until then, agents do not add or re-enable a hardware origin or clock, a hardware schema version, or code that writes hardware-labelled traces. They do not present any output as hardware evidence.

Consequences: host work (C1, P1–P5: replay, session interface, mocks, adapters against fakes) continues on synthetic or hand-constructed fixtures. The host CLI cannot ingest real hardware data until the follow-up ADR. The first hardware numbers live in an owner-written report outside this format. Contract work done now must not assume the shape of the future hardware schema.
