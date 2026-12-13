# P2 synthetic session lifecycle

Implements the merged C1 R02–R03/R11–R15 at e19ca4c (base 1151618). P1 owns measurement, sample validity and projection; SessionRunner depends only on the C1 protocols and uses injected ObserverFactory. P2 tests a deliberately scripted observer, not a second evaluator. No network, physical backend or new trace schema.

## API and ownership

    clock = FakeClock()
    backend = VirtualBackend(clock, samples)
    runner = SessionRunner(clock, backend, observer_factory, lease=backend.lease)
    report = runner.run(specs, CancellationFlag())

All users of a backend must share its explicit lease (VirtualBackend provides one). A busy lease raises SessionBusyError before backend access; no cleanup of another run. Malformed specs raise ValueError before lease acquisition, since invalid or duplicate IDs cannot satisfy exactly-once report accounting. Valid plans use a tuple of strictly separated absolute windows and one gap bound. After acquisition, every path attempts neutral cleanup, including pre-input cancellation and failed preparation. Cleanup after a trial also serves as exit cleanup if that is the last trial; a failed cleanup is not retried or reported as confirmed. Each cleanup uses an independent deadline (default 1,000,000 synthetic ns), ignores cancellation, and releases the lease even on error.

FakeClock is deterministic and manually advancing, with no external scheduler or sleeps; wait checks cancellation before advancing to its target. VirtualBackend consumes explicit synthetic Sample records in order and returns normal NoSampleBeforeDeadline only after advancing to the requested deadline with no further due record. It does not repair malformed samples; P1 evaluates them. Application delay and cleanup delay may be configured. All timestamps are synthetic_ns, and fake neutral state is None. A cancellation flag is thread-safe, but this synchronous runner requires cooperative backend methods; it can detect returned deadline overruns, not preempt a call that never returns. No physical deployment is authorized.

## Failure accounting and semantics

Check cancellation before/after calls, validate returned application timestamp, and stop on uncertain application, any operational/observer fault or cleanup failure. Typed StimulusNotApplied proves nonapplication; other application exceptions retain an unrecordable attempt with unknown applied_ns. Known late application times remain as reported. ObservationFailed retains its original reason/fault timestamp; unexpected observer exceptions are also unrecordable. Backend/cancellation exceptions after application carry no independently established terminal timestamp in this implementation, so they likewise remain unrecordable; never substitute catch time or report them as normal TIMEOUT. P1 projector rejects unrecordable reports. Sample budget (default 100,000 per trial) bounds even a non-progressing synthetic double. Ordinary sample at deadline can close directly; normal deadline exception must occur exactly at deadline, not early/late. Only observer outputs are recorded as normal terminal results; integrity checks bind them to the applied attempt and clock. A valid observed/invalid result already returned by the observer is retained even if cancellation arrives during evaluation; stop after cleanup. Normal TIMEOUT requires no cancellation at closure. Cancellation during a fake baseline wait is known pre-application cancellation. A representable invalid with ambiguous content can continue after cleanup and fresh observer preparation; other invalid reasons stop before another trial because continuity is not established. An invalid final trial may be complete with confirmed cleanup. Status FAILED takes precedence over cancellation where application or cleanup is uncertain.

Report contains every valid planned ID exactly once, in ordered results, unattempted IDs or unrecordable attempts. No trace emitted by P2. For integration use P1 evaluator/projector after its merge and add cross-module integration tests under C1-R17. This change does not claim that simulated cancellation timing or cleanup guarantees apply to any device.

## Verification

Run make check offline. Tests cover two-trial repeatability, exact deadline and normal non-detection, cancellation, known/unknown/late application, rejected baseline, typed/unexpected observer faults on all methods, disconnect and early/operational timeout, cleanup failure/overrun, exclusive lease, invalid plans, continuity stop, bounded sample count and backend overrun. All evidence synthetic.

Review acceptance: on-demand baseline acquisition is scheduled within the final gap budget, stale baseline is refused before input, R15 terminal shapes and timeout closure source are enforced, and cancellation before input is adapter-neutral. Uncertain application remains FAILED even with cancellation requested.
