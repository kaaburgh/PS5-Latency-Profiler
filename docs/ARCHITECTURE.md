# Architecture

## Decision: host-first, adapters at the boundary

The console-side observer and stimulus backend eventually share one calibrated monotonic timebase. The host orchestrates experiments, validates traces and computes statistics; transport latency is excluded from console measurements. No host dependency is allowed on the real-time event path.

    host CLI -> session manifest -> backend
                                  |-- deterministic simulator (implemented)
                                  |-- recorded replay (planned)
                                  |-- PS5 session adapter (planned)
                                        |-- bounded stimulus / neutral cleanup
                                        |-- input observation (optional)
                                        |-- frame observer (buffer content)
                                        |-- flip observer (optional)
                                        |-- bounded local event ring
                                  -> raw trace -> validator -> statistics

Proposed platform split: portable C11 console core with a thin firmware-specific adapter, and Python 3.11+ stdlib host tooling. C11 is a provisional decision to revisit after an SDK build spike. Do not introduce a payload build dependency into host CI.

## Interfaces to implement incrementally

- Clock: integer monotonic nanoseconds, clock identity, resolution and calibration. No wall clock.
- Stimulus: schedule a bounded change, record actual application and status, always restore neutral. Host request arrival is not application.
- Observer: sample content, return frame identity and observation interval; distinguish content recognition from transport. Optional flip/GPU markers are independent measurements. P1 must establish sample identity/ownership, fresh baseline and sampling-gap semantics; v1 is synthetic only. Hardware acquisition requires a reviewed versioned contract.
- Session: capability handshake, firmware/model/target identity, single active run, bounded duration, cancellation, error and cleanup. Unknown capabilities fail closed.
- Trace sink: append-only raw records, sequence numbers and explicit lost-event counter. Timing path does not block on network or disk. Flush outside critical path; invalidate runs with lost events until a versioned partial-data policy exists.
- Host transport: local test double first. No exposed service or arbitrary payload execution. Future authorized console transport must be explicit, bounded and local-network restricted.

## Measurement boundaries

M0 = actual virtual stimulus application. M1 = game receives state (optional). M2 = first correlated GPU-ready frame (optional). M3 = first observation of corresponding changed content at the chosen buffer. M4 = corresponding flip (optional). M3-M0 is the first target; it is NOT photon latency or necessarily scan-out latency. M4 and M2 are separate endpoints, not inferred from M3.

Correlation is mandatory: record trial ID, stimulus type, frame identity, actual sample times and negative/positive observation interval. A buffer slot index alone is not a frame identity. Do not infer causality from timestamp proximity. Unknown or absent stages stay absent.

## Non-goals

No game-specific patches, arbitrary memory access service, firmware modification, or automatic jailbreak. No physical deployment from untrusted CI. No assumption that the first source of frame pixels equals the final display pipeline.
