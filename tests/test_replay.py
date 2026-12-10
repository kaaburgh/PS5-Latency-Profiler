"""Synthetic P1 acceptance cases against the merged C1 contract."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from profiler.contracts import (
    Button, ButtonStimulus, Decision, InvalidReason, ObservationFailed,
    ObservationRejected, Outcome, Sample, SampleStatus, SessionReport,
    SessionStatus, StickControl, StickStimulus, TrialResult, TrialSpec,
    UnrecordableAttempt,
)
from profiler.replay import (
    ReplayObserverFactory, SignalDetector, V1Projector, encode_signal, replay,
)
from profiler.trace import simulate, summarize

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/replay-observed.json"


def spec(trial=1, start=10, deadline=25, gap=5):
    return TrialSpec(trial, StickStimulus(StickControl.RIGHT, 100, 0), start, deadline, gap)


def sample(seq, frame, time, x=0, y=0, nuisance=0, trial=1):
    return Sample(trial, seq, frame, time, SampleStatus.OK, encode_signal(x, y, nuisance))


def start_observer(s=None):
    s = s or spec()
    session = ReplayObserverFactory(SignalDetector())()
    obs = session.prepare(s, sample(1, 1, s.stimulus_at_ns - 1, trial=s.trial_id))
    obs.start(s.stimulus_at_ns)
    return session, obs


class ObserverTests(unittest.TestCase):
    def test_direction_and_unrelated_motion(self):
        session, obs = start_observer()
        self.assertIsNone(obs.feed(sample(2, 2, 12, nuisance=8)))
        self.assertIsNone(obs.feed(sample(3, 3, 15, x=-100)))
        result = obs.feed(sample(4, 4, 20, x=100))
        self.assertEqual((result.outcome, result.previous_negative_ns, result.terminal_ns),
                         (Outcome.OBSERVED, 15, 20))

    def test_repeat_identity_and_gap_boundary(self):
        _, obs = start_observer()
        self.assertIsNone(obs.feed(sample(2, 1, 14)))
        self.assertEqual(obs.feed(sample(3, 2, 19, x=100)).outcome, Outcome.OBSERVED)

    def test_timeout_tail_and_baseline_only(self):
        for last, expected, reason in [(20, Outcome.TIMEOUT, None),
                (21, Outcome.TIMEOUT, None), (19, Outcome.INVALID, InvalidReason.STALE_SAMPLE),
                (None, Outcome.INVALID, InvalidReason.MISSING_FRAME)]:
            with self.subTest(last=last):
                _, obs = start_observer()
                if last is not None:
                    for seq, t in enumerate([12, 16, last], 2):
                        self.assertIsNone(obs.feed(sample(seq, seq, t)))
                result = obs.close_at_deadline()
                self.assertEqual((result.outcome, result.reason, result.terminal_ns),
                                 (expected, reason, 25))
                self.assertEqual(obs.diagnostics["last_negative_ns"], last if last is not None else 9)

    def test_positive_at_deadline(self):
        _, obs = start_observer()
        for seq, t in enumerate([14, 19, 24], 2):
            self.assertIsNone(obs.feed(sample(seq, seq, t)))
        self.assertEqual(obs.feed(sample(5, 5, 25, x=100)).terminal_ns, 25)

    def test_invalid_sample_reasons_and_no_resync(self):
        cases = [
            (sample(3, 2, 12), InvalidReason.MISSING_FRAME),
            (sample(1, 2, 12), InvalidReason.STALE_SAMPLE),
            (sample(2, 1, 12, x=100), InvalidReason.STALE_SAMPLE),
            (sample(2, 0, 12), InvalidReason.STALE_SAMPLE),
            (sample(2, 2, 15), InvalidReason.STALE_SAMPLE),
            (sample(2, 2, 12, trial=2), InvalidReason.STALE_SAMPLE),
            (Sample(1, 2, None, 12, SampleStatus.MISSING, b""), InvalidReason.MISSING_FRAME),
            (Sample(1, 2, None, 12, SampleStatus.OVERWRITTEN, b""), InvalidReason.MISSING_FRAME),
        ]
        for bad, reason in cases:
            with self.subTest(bad=bad):
                session, obs = start_observer()
                result = obs.feed(bad)
                self.assertEqual((result.outcome, result.reason), (Outcome.INVALID, reason))
                with self.assertRaises(ObservationRejected):
                    session.prepare(spec(2, 30, 45), sample(3, 3, 29, trial=2))

    def test_unrecordable_fault_timestamp(self):
        for timestamp in (None, 10, 26):
            with self.subTest(timestamp=timestamp):
                _, obs = start_observer()
                with self.assertRaises(ObservationFailed) as ctx:
                    obs.feed(sample(2, 2, timestamp))
                self.assertEqual(ctx.exception.fault_ns, timestamp)
        session = ReplayObserverFactory(SignalDetector())()
        obs = session.prepare(spec(), sample(1, 1, 4))
        with self.assertRaises(ObservationFailed) as ctx:
            obs.start(10)
        self.assertEqual(ctx.exception.fault_ns, 10)

    def test_baseline_and_cross_trial_continuity(self):
        session = ReplayObserverFactory(SignalDetector())()
        with self.assertRaises(ObservationRejected):
            session.prepare(spec(), sample(1, 1, 9, x=100))
        session, obs = start_observer()
        obs.feed(sample(2, 2, 12, x=100))
        with self.assertRaises(ObservationRejected):
            session.prepare(spec(2, 30, 45), sample(3, 3, 12, trial=2))
        session, obs = start_observer()
        obs.feed(sample(2, 2, 12, x=100))
        next_obs = session.prepare(spec(2, 30, 45), sample(3, 3, 29, trial=2))
        next_obs.start(30)
        self.assertEqual(next_obs.feed(sample(4, 4, 32, x=100, trial=2)).outcome, Outcome.OBSERVED)

    def test_detector_button_and_malformed_payload(self):
        detector = SignalDetector()
        s = TrialSpec(1, ButtonStimulus(Button.CROSS), 10, 25, 5)
        baseline = sample(1, 1, 9)
        self.assertIs(detector.check_baseline(s, baseline), Decision.NEGATIVE)
        self.assertIs(detector.classify(s, baseline, sample(2, 2, 12, x=1)), Decision.POSITIVE)
        bad = Sample(1, 2, 2, 12, SampleStatus.OK, b"")
        self.assertIs(detector.classify(s, baseline, bad), Decision.AMBIGUOUS)


class ReplayTests(unittest.TestCase):
    def test_fixture_and_cli(self):
        fixture = json.loads(FIXTURE.read_text())
        result = replay(fixture)
        self.assertEqual(result.trace["origin"], "synthetic")
        self.assertEqual(summarize(result.trace)["observed_only_upper_latency_ns"]["p50"], 10)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "trace.json"
            command = [sys.executable, "-m", "profiler", "replay", str(FIXTURE), "--output", str(path)]
            first = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(json.loads(path.read_text()), result.trace)
            second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(second.returncode, 2)
            self.assertEqual(json.loads(path.read_text()), result.trace)

    def test_reject_bad_fixture_and_trailing_samples(self):
        fixture = json.loads(FIXTURE.read_text())
        for edit in (
            lambda f: f.update(origin="other"),
            lambda f: f["trials"][0].update(applied_ns=True),
            lambda f: f["trials"][0]["samples"].append(copy.deepcopy(f["trials"][0]["samples"][-1])),
            lambda f: f["trials"][0]["baseline"].update(payload_hex="zz"),
        ):
            f = copy.deepcopy(fixture)
            edit(f)
            with self.assertRaises(ValueError):
                replay(f)

    def test_projection_rejects_loss_and_unrecordable(self):
        config = simulate(1)["config"]
        projector = V1Projector()
        empty = SessionReport(SessionStatus.COMPLETE, (), (), (), True, None)
        self.assertIsNone(projector.project(empty, config, dropped_events=0))
        for dropped in (1, True, None):
            with self.assertRaises(ValueError):
                projector.project(empty, config, dropped_events=dropped)
        with self.assertRaises(ValueError):
            projector.project(empty, {}, dropped_events=0)
        failed = SessionReport(SessionStatus.FAILED, (), (),
                               (UnrecordableAttempt(1, 10, "synthetic fault"),), True, "fault")
        with self.assertRaises(ValueError):
            projector.project(failed, config, dropped_events=0)
        bad = SessionReport(SessionStatus.COMPLETE,
                            (TrialResult(1, Outcome.TIMEOUT, 1, 2, 7, None, None),),
                            (), (), True, None)
        with self.assertRaises(ValueError):
            projector.project(bad, config, dropped_events=0)
