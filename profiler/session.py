"""Bounded synthetic session orchestration; C1-R02/R03/R11–R15.

This module has no network or physical backend and never evaluates detector decisions.
"""
from collections import deque
from threading import Event, Lock

from .contracts import (
    Button, ButtonStimulus, InvalidReason, NoSampleBeforeDeadline, ObservationFailed,
    ObservationRejected, Outcome, Sample, SessionReport, SessionStatus,
    StimulusNotApplied, StickControl, StickStimulus, TrialResult, TrialSpec,
    UnrecordableAttempt,
)
from .trace import integer, require


class SessionBusyError(RuntimeError):
    """The explicitly shared backend lease is held by another session."""


class CancellationFlag:
    def __init__(self):
        self._event = Event()

    def cancel(self):
        self._event.set()

    def requested(self):
        return self._event.is_set()


class FakeClock:
    """Manually advancing monotonic clock, with no sleep or external events."""

    def __init__(self, initial_ns=0):
        require(integer(initial_ns), "invalid initial time")
        self._now = initial_ns

    def now_ns(self):
        return self._now

    def advance_to(self, time_ns):
        require(integer(time_ns) and time_ns >= self._now, "clock cannot go backward")
        self._now = time_ns

    def wait_until_ns(self, deadline_ns, cancellation):
        require(integer(deadline_ns) and deadline_ns >= self._now, "invalid wait deadline")
        if not cancellation.requested():
            self.advance_to(deadline_ns)


class VirtualBackend:
    """Scripted synthetic acquisitions; no interpretation or sample repair."""

    def __init__(self, clock, samples=(), *, apply_delay_ns=0, cleanup_delay_ns=0):
        require(integer(apply_delay_ns) and integer(cleanup_delay_ns), "invalid delay")
        self.clock = clock
        self.samples = deque(samples)
        self.apply_delay_ns = apply_delay_ns
        self.cleanup_delay_ns = cleanup_delay_ns
        self.lease = Lock()
        self.state = None
        self.calls = []

    def apply(self, stimulus, deadline_ns, cancellation):
        self.calls.append(("apply", self.clock.now_ns()))
        if cancellation.requested():
            raise StimulusNotApplied("cancelled before application")
        due = self.clock.now_ns() + self.apply_delay_ns
        if due >= deadline_ns:
            self.clock.wait_until_ns(deadline_ns, cancellation)
            raise StimulusNotApplied("application would miss deadline")
        self.clock.wait_until_ns(due, cancellation)
        if cancellation.requested():
            raise StimulusNotApplied("cancelled before application")
        self.state = stimulus
        return self.clock.now_ns()

    def sample(self, trial_id, deadline_ns, cancellation):
        self.calls.append(("sample", self.clock.now_ns(), trial_id))
        if cancellation.requested():
            raise RuntimeError("cancelled before acquisition")
        if self.samples:
            pending = self.samples[0]
            if isinstance(pending, Sample) and integer(pending.t_ns):
                if pending.t_ns <= deadline_ns:
                    self.clock.wait_until_ns(max(self.clock.now_ns(), pending.t_ns), cancellation)
                    if cancellation.requested():
                        raise RuntimeError("cancelled before acquisition")
                    return self.samples.popleft()
            else:
                # The observer owns malformed-sample classification.
                return self.samples.popleft()
        self.clock.wait_until_ns(deadline_ns, cancellation)
        if cancellation.requested():
            raise RuntimeError("cancelled before acquisition")
        raise NoSampleBeforeDeadline("normal synthetic deadline")

    def neutralize(self, deadline_ns):
        self.calls.append(("neutralize", self.clock.now_ns()))
        due = self.clock.now_ns() + self.cleanup_delay_ns
        if due > deadline_ns:
            self.clock.advance_to(deadline_ns)
            raise TimeoutError("synthetic neutralization deadline")
        self.clock.advance_to(due)
        self.state = None


def _validate_specs(specs):
    require(type(specs) is tuple, "specs must be an ordered tuple")
    seen = set()
    previous_deadline = -1
    gap = None
    for spec in specs:
        require(isinstance(spec, TrialSpec) and integer(spec.trial_id, 1)
                and spec.trial_id not in seen, "invalid/duplicate trial ID")
        require(integer(spec.stimulus_at_ns) and integer(spec.deadline_ns)
                and previous_deadline < spec.stimulus_at_ns < spec.deadline_ns,
                "invalid or overlapping trial windows")
        require(integer(spec.max_sample_gap_ns, 1)
                and (gap is None or gap == spec.max_sample_gap_ns), "invalid/inconsistent gap")
        value = spec.stimulus
        if isinstance(value, StickStimulus):
            require(isinstance(value.control, StickControl)
                    and type(value.x) is int and -1000 <= value.x <= 1000
                    and type(value.y) is int and -1000 <= value.y <= 1000
                    and (value.x, value.y) != (0, 0), "invalid stick stimulus")
        else:
            require(isinstance(value, ButtonStimulus) and isinstance(value.button, Button),
                    "invalid button stimulus")
        seen.add(spec.trial_id)
        previous_deadline, gap = spec.deadline_ns, spec.max_sample_gap_ns


def _detail(error):
    if isinstance(error, ObservationFailed):
        return f"{error.reason.value}: {error}; fault_ns={error.fault_ns!r}"
    if isinstance(error, ObservationRejected):
        return f"{error.reason.value}: {error}"
    return f"{type(error).__name__}: {error}"


class _Cancelled(RuntimeError):
    pass


class SessionRunner:
    """One bounded run with an explicit lease shared by all users of a backend.

    A real adapter is not provided. Deadlines are cooperative: a blocking backend
    that never returns cannot be preempted by this synchronous host runner.
    """

    def __init__(self, clock, backend, observer_factory, *, lease,
                 cleanup_budget_ns=1_000_000, max_samples_per_trial=100_000):
        require(integer(cleanup_budget_ns, 1) and integer(max_samples_per_trial, 1),
                "invalid session budgets")
        self.clock = clock
        self.backend = backend
        self.observer_factory = observer_factory
        self.lease = lease
        self.cleanup_budget_ns = cleanup_budget_ns
        self.max_samples_per_trial = max_samples_per_trial

    def _check(self, cancellation):
        if cancellation.requested():
            raise _Cancelled("cancellation requested")

    def _time(self):
        now = self.clock.now_ns()
        require(integer(now), "invalid synthetic clock time")
        return now

    def _bounded(self, deadline_ns):
        require(self._time() <= deadline_ns, "backend/clock deadline overrun")

    def _sample(self, trial_id, deadline_ns, cancellation):
        self._check(cancellation)
        sample = self.backend.sample(trial_id, deadline_ns, cancellation)
        self._bounded(deadline_ns)
        self._check(cancellation)
        # Only the clock-domain scheduling invariant; observer owns acquisition validity.
        if isinstance(sample, Sample) and integer(sample.t_ns):
            require(sample.t_ns <= self._time(), "acquisition timestamp is in the future")
        return sample

    def _observe(self, spec, observer, applied, cancellation):
        observer.start(applied)
        self._check(cancellation)
        self._bounded(spec.deadline_ns)
        closed_at_deadline = False
        for _ in range(self.max_samples_per_trial):
            self._check(cancellation)
            try:
                sample = self._sample(spec.trial_id, spec.deadline_ns, cancellation)
            except NoSampleBeforeDeadline:
                self._check(cancellation)
                require(self._time() == spec.deadline_ns, "premature/late normal deadline exception")
                closed_at_deadline = True
                result = observer.close_at_deadline()
                break
            result = observer.feed(sample)
            self._bounded(spec.deadline_ns)
            if result is not None:
                break
            self._check(cancellation)
            if (isinstance(sample, Sample) and type(sample.t_ns) is int
                    and sample.t_ns == spec.deadline_ns
                    and self._time() == spec.deadline_ns):
                closed_at_deadline = True
                result = observer.close_at_deadline()
                break
        else:
            raise RuntimeError("sample budget exhausted")
        self._bounded(spec.deadline_ns)
        # Report accounting only; detector and acquisition semantics belong to P1.
        require(isinstance(result, TrialResult) and result.trial_id == spec.trial_id
                and type(result.trial_id) is int and result.applied_ns == applied
                and type(result.applied_ns) is int and integer(result.terminal_ns)
                and applied < result.terminal_ns <= spec.deadline_ns
                and result.terminal_ns <= self._time()
                and isinstance(result.outcome, Outcome), "invalid observer terminal record")
        # A known observed/invalid terminal is already evidence. Keep it even
        # if cancellation arrived during evaluation; the caller stops after cleanup.
        # A normal timeout, unlike such a terminal, requires no cancellation.
        if result.outcome is Outcome.OBSERVED:
            require(integer(result.frame_id) and integer(result.previous_negative_ns)
                    and result.previous_negative_ns < result.terminal_ns
                    and result.reason is None, "invalid observed record shape")
        elif result.outcome is Outcome.TIMEOUT:
            # Optional negative-observation diagnostics, not a positive frame.
            # P1 owns their measurement semantics and the v1 projection.
            require(closed_at_deadline and result.terminal_ns == spec.deadline_ns
                    and result.reason is None
                    and (result.frame_id is None or integer(result.frame_id))
                    and (result.previous_negative_ns is None
                         or (integer(result.previous_negative_ns)
                             and result.previous_negative_ns <= result.terminal_ns)),
                    "invalid timeout record shape or source")
            self._check(cancellation)
        else:
            require(result.frame_id is None and result.previous_negative_ns is None,
                    "unexpected observation fields")
            require(isinstance(result.reason, InvalidReason), "invalid reason")
        return result

    def _cleanup(self):
        try:
            deadline = self._time() + self.cleanup_budget_ns
            self.backend.neutralize(deadline)
            self._bounded(deadline)
            return None
        except Exception as error:
            return "neutral cleanup failed: " + _detail(error)

    def run(self, specs, cancellation):
        # Reject malformed plans before lease or backend access: invalid IDs cannot
        # form an exactly-once report. All acquired leases have a cleanup path.
        _validate_specs(specs)
        if not self.lease.acquire(blocking=False):
            raise SessionBusyError("backend session lease is busy")
        results, unrecordable, remaining = [], [], [spec.trial_id for spec in specs]
        status = SessionStatus.COMPLETE
        detail = None
        cleanup_confirmed = True
        needs_cleanup = True

        def fail(message):
            nonlocal status, detail
            status = SessionStatus.FAILED
            detail = message if detail is None else detail + "; " + message

        def cleanup():
            nonlocal cleanup_confirmed, needs_cleanup
            needs_cleanup = False
            error = self._cleanup()
            if error is not None:
                cleanup_confirmed = False
                fail(error)

        def cancelled(message):
            nonlocal status, detail
            if status is not SessionStatus.FAILED:
                status, detail = SessionStatus.CANCELLED, message

        try:
            try:
                self._check(cancellation)
                observation_session = self.observer_factory()
                self._check(cancellation)
                for spec in specs:
                    needs_cleanup = True
                    applied = None
                    application_uncertain = False
                    try:
                        self._check(cancellation)
                        self._bounded(spec.stimulus_at_ns)
                        # Schedule acquisition near input, rather than immediately
                        # after cleanup. Reserve the other half of the gap for
                        # acquisition/application timing variation.
                        lead = max(1, spec.max_sample_gap_ns // 2)
                        baseline_at = max(self._time(), spec.stimulus_at_ns - lead)
                        self.clock.wait_until_ns(baseline_at, cancellation)
                        self._check(cancellation)
                        require(self._time() == baseline_at, "wait missed baseline schedule")
                        baseline = self._sample(spec.trial_id, spec.stimulus_at_ns, cancellation)
                        observer = observation_session.prepare(spec, baseline)
                        require(isinstance(baseline, Sample) and integer(baseline.t_ns)
                                and 0 <= spec.stimulus_at_ns - baseline.t_ns <= spec.max_sample_gap_ns,
                                "baseline outside scheduled freshness budget")
                        self._check(cancellation)
                        self.clock.wait_until_ns(spec.stimulus_at_ns, cancellation)
                        self._check(cancellation)
                        require(self._time() == spec.stimulus_at_ns, "wait missed stimulus schedule")

                        # From the call until a typed known-nonapplication or a valid
                        # return, input application may have happened.
                        application_uncertain = True
                        try:
                            actual = self.backend.apply(spec.stimulus, spec.deadline_ns, cancellation)
                        except StimulusNotApplied:
                            application_uncertain = False
                            raise
                        if integer(actual):
                            applied = actual
                            application_uncertain = False
                        require(applied is not None and
                                spec.stimulus_at_ns <= applied < spec.deadline_ns
                                and applied <= self._time(), "invalid actual application timestamp")
                        self._bounded(spec.deadline_ns)
                        self._check(cancellation)
                        result = self._observe(spec, observer, applied, cancellation)
                        results.append(result)
                        remaining.remove(spec.trial_id)
                        if (result.outcome is Outcome.INVALID
                                and result.reason is not InvalidReason.AMBIGUOUS and remaining):
                            fail("invalid observation; continuity not established for another trial")
                    except Exception as error:
                        message = _detail(error)
                        if applied is not None or application_uncertain:
                            # No trustworthy terminal timestamp is carried by these
                            # failures. Never invent one from the time of detection.
                            unrecordable.append(UnrecordableAttempt(spec.trial_id, applied, message))
                            remaining.remove(spec.trial_id)
                            fail(message)
                        elif cancellation.requested():
                            # No input was applied (or explicitly known not to
                            # have been applied). Any adapter may signal cancellation
                            # via its own exception; preserve that diagnostic.
                            cancelled(message)
                        else:
                            fail(message)
                    finally:
                        cleanup()
                    if status is not SessionStatus.COMPLETE:
                        break
                    if cancellation.requested():
                        cancelled("cancellation requested after trial cleanup")
                        break
            except _Cancelled as error:
                cancelled(str(error))
            except Exception as error:
                if cancellation.requested():
                    cancelled(_detail(error))
                else:
                    fail(_detail(error))
        finally:
            try:
                if needs_cleanup:
                    cleanup()
            finally:
                self.lease.release()
        return SessionReport(status, tuple(results), tuple(remaining),
                             tuple(unrecordable), cleanup_confirmed, detail)
