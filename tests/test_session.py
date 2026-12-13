"""P2 lifecycle acceptance tests; scripted observers, synthetic fake backend only."""
import unittest

from profiler.contracts import (
    Button, ButtonStimulus, InvalidReason, NoSampleBeforeDeadline, ObservationFailed,
    ObservationRejected, Outcome, Sample, SampleStatus, SessionStatus,
    StimulusNotApplied, StickControl, StickStimulus, TrialResult, TrialSpec,
)
from profiler.session import (
    CancellationFlag, FakeClock, SessionBusyError, SessionRunner, VirtualBackend,
)


def spec(i=1, start=10, deadline=25):
    return TrialSpec(i, ButtonStimulus(Button.CROSS), start, deadline, 5)


def sample(i, seq, t):
    return Sample(i, seq, seq, t, SampleStatus.OK, b"synthetic")


class ScriptedObserver:
    """A deliberate double, not a second measurement evaluator."""
    def __init__(self, spec, baseline, action):
        self.spec, self.baseline, self.action = spec, baseline, action
        self.applied = None
        self.calls = []

    def start(self, applied_ns):
        self.calls.append("start")
        self.applied = applied_ns
        if self.action[0] == "start":
            raise self.action[1]

    def feed(self, sample):
        self.calls.append("feed")
        if self.action[0] == "feed":
            raise self.action[1]
        if self.action[0] == "observed":
            return TrialResult(self.spec.trial_id, Outcome.OBSERVED, self.applied, sample.t_ns,
                               sample.frame_id, self.baseline.t_ns, None)
        if self.action[0] == "invalid":
            return TrialResult(self.spec.trial_id, Outcome.INVALID, self.applied, sample.t_ns,
                               None, None, self.action[1])
        return None

    def close_at_deadline(self):
        self.calls.append("close")
        if self.action[0] == "close":
            raise self.action[1]
        return TrialResult(self.spec.trial_id, Outcome.TIMEOUT, self.applied,
                           self.spec.deadline_ns, None, None, None)


class ScriptedFactory:
    def __init__(self, actions=()):
        self.actions = dict(actions)
        self.observers = []
        self.created = 0

    def __call__(self):
        self.created += 1
        return self

    def prepare(self, spec, baseline):
        action = self.actions.get(spec.trial_id, ("observed",))
        if action[0] == "prepare":
            raise action[1]
        observer = ScriptedObserver(spec, baseline, action)
        self.observers.append(observer)
        return observer


def build(samples=None, actions=(), backend_type=VirtualBackend, **kwargs):
    clock = FakeClock()
    backend = backend_type(clock, tuple(samples if samples is not None else
                                        (sample(1, 1, 9), sample(1, 2, 12))))
    flag = CancellationFlag()
    factory = ScriptedFactory(actions)
    runner = SessionRunner(clock, backend, factory, lease=backend.lease, **kwargs)
    return clock, backend, flag, factory, runner


class LifecycleTests(unittest.TestCase):
    def assert_released(self, backend):
        self.assertTrue(backend.lease.acquire())
        backend.lease.release()

    def test_repeatable_two_trials_and_cleanup(self):
        samples = (sample(1, 1, 9), sample(1, 2, 12), sample(2, 3, 39), sample(2, 4, 42))
        reports = []
        for _ in range(2):
            clock, backend, flag, factory, runner = build(samples)
            result = runner.run((spec(), spec(2, 40, 55)), flag)
            reports.append(result)
            self.assertEqual(result.status, SessionStatus.COMPLETE)
            self.assertEqual([x.applied_ns for x in result.results], [10, 40])
            self.assertEqual(result.origin, "synthetic")
            self.assertEqual(result.clock, "synthetic_ns")
            self.assertEqual(result.unattempted_trial_ids, ())
            self.assertEqual(result.unrecordable_attempts, ())
            self.assertTrue(result.cleanup_confirmed)
            self.assertIsNone(backend.state)
            self.assertEqual([c[0] for c in backend.calls],
                             ["sample", "apply", "sample", "neutralize",
                              "sample", "apply", "sample", "neutralize"])
            self.assertEqual(factory.created, 1)
            self.assert_released(backend)
        self.assertEqual(reports[0], reports[1])

    def test_normal_deadline_and_sample_at_deadline(self):
        for last in (12, 25):
            with self.subTest(last=last):
                clock, backend, flag, factory, runner = build(
                    (sample(1, 1, 9), sample(1, 2, last)), [(1, ("timeout",))])
                report = runner.run((spec(),), flag)
                self.assertEqual(report.results[0].outcome, Outcome.TIMEOUT)
                self.assertEqual(clock.now_ns(), 25)
                self.assertEqual(factory.observers[0].calls, ["start", "feed", "close"])
                self.assertEqual(sum(c[0] == "sample" for c in backend.calls), 3 if last < 25 else 2)

    def test_cancel_before_input_and_known_nonapplication(self):
        clock, backend, flag, factory, runner = build()
        flag.cancel()
        report = runner.run((spec(), spec(2, 40, 55)), flag)
        self.assertEqual(report.status, SessionStatus.CANCELLED)
        self.assertEqual(report.unattempted_trial_ids, (1, 2))
        self.assertEqual([c[0] for c in backend.calls], ["neutralize"])
        self.assert_released(backend)

        class NotApplied(VirtualBackend):
            def apply(self, stimulus, deadline_ns, cancellation):
                raise StimulusNotApplied("known no application")
        _, backend, flag, _, runner = build(backend_type=NotApplied)
        report = runner.run((spec(),), flag)
        self.assertEqual(report.status, SessionStatus.FAILED)
        self.assertEqual(report.unattempted_trial_ids, (1,))
        self.assertEqual(report.unrecordable_attempts, ())
        self.assertTrue(report.cleanup_confirmed)

    def test_apply_exception_late_and_bad_return(self):
        for value in (ConnectionError("uncertain"), 25, True):
            with self.subTest(value=value):
                class BadApply(VirtualBackend):
                    def apply(self, stimulus, deadline_ns, cancellation):
                        if isinstance(value, Exception):
                            raise value
                        return value
                _, backend, flag, _, runner = build(backend_type=BadApply)
                report = runner.run((spec(), spec(2, 40, 55)), flag)
                self.assertEqual(report.status, SessionStatus.FAILED)
                self.assertEqual(report.unattempted_trial_ids, (2,))
                self.assertEqual(len(report.unrecordable_attempts), 1)
                self.assertEqual(report.unrecordable_attempts[0].applied_ns,
                                 25 if type(value) is int else None)
                self.assertEqual(report.results, ())
                self.assertTrue(report.cleanup_confirmed)
                self.assert_released(backend)

    def test_cancellation_after_application_is_not_timeout(self):
        class Cancelling(VirtualBackend):
            def apply(self, stimulus, deadline_ns, cancellation):
                applied = super().apply(stimulus, deadline_ns, cancellation)
                cancellation.cancel()
                return applied
        _, backend, flag, _, runner = build(backend_type=Cancelling)
        result = runner.run((spec(), spec(2, 40, 55)), flag)
        self.assertEqual(result.status, SessionStatus.FAILED)
        self.assertEqual(result.unrecordable_attempts[0].applied_ns, 10)
        self.assertEqual(result.unattempted_trial_ids, (2,))
        self.assertEqual(result.results, ())
        self.assertIsNone(backend.state)

    def test_prepare_rejected_no_application(self):
        _, backend, flag, _, runner = build(actions=[(1, ("prepare", ObservationRejected(
            InvalidReason.AMBIGUOUS, "baseline rejected")))])
        result = runner.run((spec(),), flag)
        self.assertEqual(result.status, SessionStatus.FAILED)
        self.assertEqual(result.unattempted_trial_ids, (1,))
        self.assertFalse(any(c[0] == "apply" for c in backend.calls))
        self.assertTrue(result.cleanup_confirmed)

    def test_observer_faults_preserve_known_application(self):
        for method in ("start", "feed", "close"):
            for error in (ObservationFailed(InvalidReason.STALE_SAMPLE, "synthetic fault", None),
                          RuntimeError("observer bug")):
                with self.subTest(method=method, error=error):
                    _, backend, flag, _, runner = build(actions=[(1, (method, error))])
                    result = runner.run((spec(), spec(2, 40, 55)), flag)
                    self.assertEqual(result.status, SessionStatus.FAILED)
                    self.assertEqual(result.results, ())
                    self.assertEqual(result.unattempted_trial_ids, (2,))
                    self.assertEqual(result.unrecordable_attempts[0].applied_ns, 10)
                    self.assertIn(str(error), result.unrecordable_attempts[0].detail)
                    if isinstance(error, ObservationFailed):
                        self.assertIn("fault_ns=None", result.unrecordable_attempts[0].detail)
                        self.assertIn("stale_sample", result.unrecordable_attempts[0].detail)
                    self.assertTrue(result.cleanup_confirmed)
                    self.assertIsNone(backend.state)

    def test_disconnect_timeout_and_early_normal_exception(self):
        for error in (ConnectionError("disconnect"), TimeoutError("transport timeout"),
                      NoSampleBeforeDeadline("early")):
            with self.subTest(error=error):
                class FailingSample(VirtualBackend):
                    def sample(self, trial_id, deadline_ns, cancellation):
                        if self.state is not None:
                            raise error
                        return super().sample(trial_id, deadline_ns, cancellation)
                _, backend, flag, _, runner = build(backend_type=FailingSample)
                report = runner.run((spec(),), flag)
                self.assertEqual(report.status, SessionStatus.FAILED)
                self.assertEqual(report.results, ())
                self.assertEqual(report.unrecordable_attempts[0].applied_ns, 10)
                self.assertTrue(report.cleanup_confirmed)
                self.assertIsNone(backend.state)

    def test_cleanup_failure_stops_and_releases(self):
        for overrun in (False, True):
            with self.subTest(overrun=overrun):
                class BadCleanup(VirtualBackend):
                    def neutralize(self, deadline_ns):
                        if overrun:
                            self.clock.advance_to(deadline_ns + 1)
                            return
                        raise ConnectionError("cleanup failed")
                _, backend, flag, _, runner = build(backend_type=BadCleanup)
                report = runner.run((spec(), spec(2, 40, 55)), flag)
                self.assertEqual(report.status, SessionStatus.FAILED)
                self.assertFalse(report.cleanup_confirmed)
                self.assertEqual(len(report.results), 1)
                self.assertEqual(report.unattempted_trial_ids, (2,))
                self.assert_released(backend)

    def test_exclusive_lease_and_invalid_spec_before_backend(self):
        _, backend, flag, factory, runner = build()
        self.assertTrue(backend.lease.acquire())
        try:
            with self.assertRaises(SessionBusyError):
                runner.run((spec(),), flag)
            self.assertEqual(backend.calls, [])
        finally:
            backend.lease.release()
        bad = (
            (spec(), spec(1, 40, 55)),
            (spec(), spec(2, 25, 45)),
            (TrialSpec(1, StickStimulus(StickControl.LEFT, 0, 0), 10, 25, 5),),
            (TrialSpec(True, ButtonStimulus(Button.CROSS), 10, 25, 5),),
        )
        for specs in bad:
            with self.subTest(specs=specs), self.assertRaises(ValueError):
                runner.run(specs, flag)
        self.assertEqual(backend.calls, [])
        self.assertEqual(factory.created, 0)

    def test_invalid_continuity_stops_before_next_attempt(self):
        _, backend, flag, _, runner = build(actions=[(1, ("invalid", InvalidReason.MISSING_FRAME))])
        report = runner.run((spec(), spec(2, 40, 55)), flag)
        self.assertEqual(report.status, SessionStatus.FAILED)
        self.assertEqual(report.results[0].reason, InvalidReason.MISSING_FRAME)
        self.assertEqual(report.unattempted_trial_ids, (2,))
        self.assertEqual(sum(c[0] == "apply" for c in backend.calls), 1)

    def test_observation_budget_and_backend_overrun(self):
        _, backend, flag, _, runner = build(actions=[(1, ("timeout",))], max_samples_per_trial=1)
        report = runner.run((spec(),), flag)
        self.assertEqual(report.status, SessionStatus.FAILED)
        self.assertEqual(report.unrecordable_attempts[0].applied_ns, 10)
        self.assertTrue(report.cleanup_confirmed)
        class LateSample(VirtualBackend):
            def sample(self, trial_id, deadline_ns, cancellation):
                value = super().sample(trial_id, deadline_ns, cancellation)
                if self.state is not None:
                    self.clock.advance_to(deadline_ns + 1)
                return value
        _, backend, flag, _, runner = build(backend_type=LateSample)
        report = runner.run((spec(),), flag)
        self.assertEqual(report.status, SessionStatus.FAILED)
        self.assertEqual(report.results, ())
        self.assertTrue(report.cleanup_confirmed)

    def test_cancellation_during_baseline_wait(self):
        clock, backend, _, _, runner = build()
        class AtTime:
            def requested(self):
                return clock.now_ns() >= 9
        result = runner.run((spec(),), AtTime())
        self.assertEqual(result.status, SessionStatus.CANCELLED)
        self.assertEqual(result.unattempted_trial_ids, (1,))
        self.assertEqual(result.unrecordable_attempts, ())
        self.assertFalse(any(c[0] == "apply" for c in backend.calls))
        self.assertTrue(result.cleanup_confirmed)

    def test_terminal_result_retained_on_cancellation_after_feed(self):
        clock, backend, flag, factory, runner = build()
        prepare = factory.prepare
        def cancelling_prepare(spec, baseline):
            observer = prepare(spec, baseline)
            feed = observer.feed
            def feed_then_cancel(sample):
                result = feed(sample)
                flag.cancel()
                return result
            observer.feed = feed_then_cancel
            return observer
        factory.prepare = cancelling_prepare
        result = runner.run((spec(), spec(2, 40, 55)), flag)
        self.assertEqual(result.status, SessionStatus.CANCELLED)
        self.assertEqual(len(result.results), 1)
        self.assertEqual(result.results[0].outcome, Outcome.OBSERVED)
        self.assertEqual(result.unattempted_trial_ids, (2,))
        self.assertEqual(result.unrecordable_attempts, ())
        self.assertTrue(result.cleanup_confirmed)
        self.assertIsNone(backend.state)

    def test_cancellation_during_timeout_closure_is_unrecordable(self):
        _, backend, flag, factory, runner = build(actions=[(1, ("timeout",))])
        prepare = factory.prepare
        def cancelling_prepare(spec, baseline):
            observer = prepare(spec, baseline)
            close = observer.close_at_deadline
            def close_then_cancel():
                result = close()
                flag.cancel()
                return result
            observer.close_at_deadline = close_then_cancel
            return observer
        factory.prepare = cancelling_prepare
        result = runner.run((spec(),), flag)
        self.assertEqual(result.status, SessionStatus.FAILED)
        self.assertEqual(result.results, ())
        self.assertEqual(result.unrecordable_attempts[0].applied_ns, 10)
        self.assertTrue(result.cleanup_confirmed)
        self.assertIsNone(backend.state)

    def test_on_demand_baseline_is_scheduled_near_stimulus(self):
        class OnDemand(VirtualBackend):
            def sample(self, trial_id, deadline_ns, cancellation):
                self.calls.append(("sample", self.clock.now_ns(), trial_id))
                self.clock.advance_to(self.clock.now_ns() + 1)
                return sample(trial_id, len(self.calls), self.clock.now_ns())
        clock, backend, flag, factory, runner = build(backend_type=OnDemand)
        specs = (spec(1, 1000, 1100), spec(2, 5000, 5100))
        report = runner.run(specs, flag)
        self.assertEqual(report.status, SessionStatus.COMPLETE)
        for plan, observer in zip(specs, factory.observers):
            self.assertLessEqual(observer.applied - observer.baseline.t_ns, plan.max_sample_gap_ns)
            self.assertLessEqual(observer.baseline.t_ns, plan.stimulus_at_ns)
        self.assertEqual([x.applied_ns for x in report.results], [1000, 5000])

    def test_stale_baseline_does_not_apply(self):
        _, backend, flag, _, runner = build((sample(1, 1, 1), sample(1, 2, 12)))
        report = runner.run((spec(),), flag)
        self.assertEqual(report.status, SessionStatus.FAILED)
        self.assertEqual(report.unattempted_trial_ids, (1,))
        self.assertFalse(any(c[0] == "apply" for c in backend.calls))
        self.assertTrue(report.cleanup_confirmed)

    def test_malformed_terminal_records_are_unrecordable(self):
        malformed = (
            TrialResult(1, Outcome.TIMEOUT, 10, 12, None, None, None),
            TrialResult(1, Outcome.OBSERVED, 10, 12, None, None, None),
            TrialResult(1, Outcome.OBSERVED, 10, 12, True, 9, None),
            TrialResult(1, Outcome.OBSERVED, 10, 12, 1, 9, InvalidReason.OTHER),
            TrialResult(1, Outcome.INVALID, 10, 12, 7, None, InvalidReason.AMBIGUOUS),
            TrialResult(1, Outcome.INVALID, 10, 12, None, None, "ambiguous"),
            TrialResult(1, Outcome.TIMEOUT, 10, 25, None, None, InvalidReason.OTHER),
            TrialResult(1, Outcome.OBSERVED, 10, 12, 7, 12, None),
            TrialResult(1, Outcome.OBSERVED, 10, 12, 7, 13, None),
            TrialResult(1, Outcome.TIMEOUT, 10, 25, True, None, None),
            TrialResult(1, Outcome.TIMEOUT, 10, 25, -1, None, None),
            TrialResult(1, Outcome.TIMEOUT, 10, 25, 1.0, None, None),
            TrialResult(1, Outcome.TIMEOUT, 10, 25, "7", None, None),
            TrialResult(1, Outcome.TIMEOUT, 10, 25, None, False, None),
            TrialResult(1, Outcome.TIMEOUT, 10, 25, None, -1, None),
            TrialResult(1, Outcome.TIMEOUT, 10, 25, None, 22.0, None),
            TrialResult(1, Outcome.TIMEOUT, 10, 25, None, "22", None),
            TrialResult(1, Outcome.TIMEOUT, 10, 25, None, 26, None),
            TrialResult(1, Outcome.INVALID, 10, 12, None, 11, InvalidReason.AMBIGUOUS),
        )
        for terminal in malformed:
            with self.subTest(terminal=terminal):
                last = terminal.terminal_ns
                _, backend, flag, factory, runner = build((sample(1, 1, 9), sample(1, 2, last)))
                prepare = factory.prepare
                def scripted_prepare(spec, baseline):
                    observer = prepare(spec, baseline)
                    if last == 25:
                        observer.feed = lambda sample: None
                        observer.close_at_deadline = lambda: terminal
                    else:
                        observer.feed = lambda sample: terminal
                    return observer
                factory.prepare = scripted_prepare
                report = runner.run((spec(),), flag)
                self.assertEqual(report.status, SessionStatus.FAILED)
                self.assertEqual(report.results, ())
                self.assertEqual(report.unrecordable_attempts[0].applied_ns, 10)
                self.assertTrue(report.cleanup_confirmed)

    def test_timeout_from_feed_at_deadline_is_not_normal_closure(self):
        _, backend, flag, factory, runner = build((sample(1, 1, 9), sample(1, 2, 25)))
        prepare = factory.prepare
        def scripted_prepare(spec, baseline):
            observer = prepare(spec, baseline)
            observer.feed = lambda sample: TrialResult(1, Outcome.TIMEOUT, 10, 25, None, None, None)
            return observer
        factory.prepare = scripted_prepare
        report = runner.run((spec(),), flag)
        self.assertEqual(report.status, SessionStatus.FAILED)
        self.assertEqual(report.results, ())
        self.assertEqual(report.unrecordable_attempts[0].applied_ns, 10)

    def test_adapter_neutral_cancellation_before_apply(self):
        class AdapterCancelled(Exception):
            pass
        class Adapter(VirtualBackend):
            def sample(self, trial_id, deadline_ns, cancellation):
                cancellation.cancel()
                raise AdapterCancelled("acquisition cancelled")
        _, backend, flag, _, runner = build(backend_type=Adapter)
        report = runner.run((spec(),), flag)
        self.assertEqual(report.status, SessionStatus.CANCELLED)
        self.assertEqual(report.unattempted_trial_ids, (1,))
        self.assertEqual(report.unrecordable_attempts, ())
        self.assertIn("AdapterCancelled: acquisition cancelled", report.detail)
        self.assertFalse(any(c[0] == "apply" for c in backend.calls))
        self.assertTrue(report.cleanup_confirmed)
        self.assert_released(backend)

    def test_adapter_cancellation_after_uncertain_apply_remains_failed(self):
        class Adapter(VirtualBackend):
            def apply(self, stimulus, deadline_ns, cancellation):
                cancellation.cancel()
                raise RuntimeError("application uncertain")
        _, backend, flag, _, runner = build(backend_type=Adapter)
        report = runner.run((spec(),), flag)
        self.assertEqual(report.status, SessionStatus.FAILED)
        self.assertIsNone(report.unrecordable_attempts[0].applied_ns)
        self.assertEqual(report.unattempted_trial_ids, ())

    def test_timeout_preserves_optional_observation_fields_and_continues(self):
        for frame_id, previous_negative_ns in (
            (None, None), (0, None), (7, None), (None, 22), (7, 22), (7, 25),
        ):
            with self.subTest(frame_id=frame_id, previous_negative_ns=previous_negative_ns):
                samples = (sample(1, 1, 9), sample(1, 2, 22),
                           sample(2, 3, 39), sample(2, 4, 42))
                _, backend, flag, factory, runner = build(samples, [(1, ("timeout",))])
                terminal = TrialResult(1, Outcome.TIMEOUT, 10, 25,
                                       frame_id, previous_negative_ns, None)
                prepare = factory.prepare
                def scripted_prepare(plan, baseline):
                    observer = prepare(plan, baseline)
                    if plan.trial_id == 1:
                        observer.close_at_deadline = lambda: terminal
                    return observer
                factory.prepare = scripted_prepare
                report = runner.run((spec(), spec(2, 40, 55)), flag)
                self.assertEqual(report.status, SessionStatus.COMPLETE)
                self.assertEqual(report.results[0], terminal)
                self.assertEqual(report.results[1].outcome, Outcome.OBSERVED)
                self.assertEqual(report.unrecordable_attempts, ())
                self.assertEqual(report.unattempted_trial_ids, ())
                self.assertTrue(report.cleanup_confirmed)
                self.assertIsNone(backend.state)
                self.assert_released(backend)
