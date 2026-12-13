"""Deterministic synthetic observation and recorded fixture replay (C1-R04–R10, R16)."""
from collections.abc import Mapping
from dataclasses import dataclass
import struct

from .contracts import (
    Button, ButtonStimulus, Decision, InvalidReason as Reason, ObservationFailed,
    ObservationRejected, Outcome, Sample, SampleStatus, SessionReport,
    SessionStatus, StickControl, StickStimulus, TrialResult, TrialSpec,
)
from .trace import fields, integer, require, validate, validate_config


def encode_signal(x, y, nuisance=0):
    """Synthetic content only: two signed coordinates and one unrelated byte."""
    require(type(x) is int and -1000 <= x <= 1000 and
            type(y) is int and -1000 <= y <= 1000 and
            integer(nuisance) and nuisance <= 255, "invalid synthetic signal")
    return struct.pack(">hhB", x, y, nuisance)


def _signal(payload):
    if type(payload) is not bytes or len(payload) != 5:
        return None
    x, y, _ = struct.unpack(">hhB", payload)
    return (x, y) if -1000 <= x <= 1000 and -1000 <= y <= 1000 else None


def _target(stimulus):
    if isinstance(stimulus, StickStimulus) and isinstance(stimulus.control, StickControl):
        encode_signal(stimulus.x, stimulus.y)
        require((stimulus.x, stimulus.y) != (0, 0), "neutral stimulus")
        return stimulus.x, stimulus.y
    if isinstance(stimulus, ButtonStimulus) and isinstance(stimulus.button, Button):
        return list(Button).index(stimulus.button) + 1, 0
    raise ValueError("invalid stimulus")


class SignalDetector:
    """Exact synthetic target signal; nuisance byte ignored, no image claim."""

    def check_baseline(self, spec, baseline):
        value = _signal(baseline.payload)
        if value == (0, 0):
            return Decision.NEGATIVE
        return Decision.POSITIVE if value == _target(spec.stimulus) else Decision.AMBIGUOUS

    def classify(self, spec, baseline, sample):
        value = _signal(sample.payload)
        if value is None:
            return Decision.AMBIGUOUS
        return Decision.POSITIVE if value == _target(spec.stimulus) else Decision.NEGATIVE


class ReplayObserverFactory:
    def __init__(self, detector):
        self.detector = detector

    def __call__(self):
        return ReplayObservationSession(self.detector)


class ReplayObservationSession:
    def __init__(self, detector):
        self.detector = detector
        self.last_sample = None
        self.last_frame = None
        self.last_terminal = -1
        self.last_observed_frame = -1
        self.last_deadline = -1
        self.seen = set()
        self.active = None
        self.broken = False

    def _check(self, spec, sample):
        """Return first continuity/shape fault without mutating state."""
        if not isinstance(sample, Sample):
            return Reason.OTHER, "not a Sample"
        if not integer(sample.trial_id, 1) or sample.trial_id != spec.trial_id:
            return Reason.STALE_SAMPLE, "wrong sample owner"
        if not integer(sample.sample_id, 1) or not integer(sample.t_ns):
            return Reason.STALE_SAMPLE, "invalid acquisition identity/time"
        prev = self.last_sample
        if prev is not None:
            if sample.sample_id <= prev.sample_id or sample.t_ns <= prev.t_ns:
                return Reason.STALE_SAMPLE, "non-increasing acquisition identity/time"
            if sample.sample_id != prev.sample_id + 1:
                return Reason.MISSING_FRAME, "acquisition sequence gap"
        if not isinstance(sample.status, SampleStatus) or type(sample.payload) is not bytes:
            return Reason.OTHER, "invalid sample shape"
        if sample.status is not SampleStatus.OK:
            if sample.frame_id is not None or sample.payload != b"":
                return Reason.OTHER, "invalid failed sample shape"
            return Reason.MISSING_FRAME, sample.status.value
        if not integer(sample.frame_id):
            return Reason.STALE_SAMPLE, "invalid frame identity"
        previous = self.last_frame
        if previous is not None and (sample.frame_id < previous.frame_id or
                (sample.frame_id == previous.frame_id and sample.payload != previous.payload)):
            return Reason.STALE_SAMPLE, "frame identity conflict"
        return None

    def _accept(self, sample):
        self.last_sample = sample
        self.last_frame = sample

    def prepare(self, spec, baseline):
        if self.broken or self.active is not None:
            raise ObservationRejected(Reason.STALE_SAMPLE, "session cannot resynchronize")
        try:
            require(isinstance(spec, TrialSpec) and integer(spec.trial_id, 1)
                    and spec.trial_id not in self.seen
                    and integer(spec.stimulus_at_ns)
                    and integer(spec.deadline_ns) and spec.deadline_ns > spec.stimulus_at_ns
                    and spec.stimulus_at_ns > self.last_deadline
                    and integer(spec.max_sample_gap_ns, 1), "invalid trial specification")
            _target(spec.stimulus)
            issue = self._check(spec, baseline)
            if issue:
                raise ObservationRejected(*issue)
            if not self.last_terminal < baseline.t_ns <= spec.stimulus_at_ns:
                raise ObservationRejected(Reason.STALE_SAMPLE, "baseline outside trial window")
            if self.detector.check_baseline(spec, baseline) is not Decision.NEGATIVE:
                raise ObservationRejected(Reason.AMBIGUOUS, "baseline not independently negative")
        except ObservationRejected:
            self.broken = True
            raise
        except (ValueError, TypeError) as error:
            self.broken = True
            raise ObservationRejected(Reason.OTHER, str(error)) from error
        self._accept(baseline)
        self.seen.add(spec.trial_id)
        self.last_deadline = spec.deadline_ns
        self.active = ReplayTrialObserver(self, spec, baseline)
        return self.active


class ReplayTrialObserver:
    def __init__(self, session, spec, baseline):
        self.session = session
        self.spec = spec
        self.baseline = baseline
        self.applied_ns = None
        self.negative = baseline
        self.post_negative = False
        self.done = False
        self.diagnostics = {"last_negative_ns": baseline.t_ns, "tail_gap_ns": None,
                            "fault": None, "fault_ns": None}

    def _fail(self, reason, detail, time):
        self.done = True
        self.session.broken = True
        self.session.active = None
        self.diagnostics.update(fault=detail, fault_ns=time)
        raise ObservationFailed(reason, detail, time if integer(time) else None)

    def start(self, applied_ns):
        if self.done or self.applied_ns is not None:
            raise RuntimeError("observer cannot restart")
        s = self.spec
        self.applied_ns = applied_ns
        if (not integer(applied_ns) or not s.stimulus_at_ns <= applied_ns < s.deadline_ns
                or applied_ns - self.baseline.t_ns > s.max_sample_gap_ns):
            self._fail(Reason.STALE_SAMPLE, "invalid application/baseline gap", applied_ns)

    def _finish(self, outcome, time, reason=None, frame=None, detail=None, broken=False):
        result = TrialResult(self.spec.trial_id, outcome, self.applied_ns, time,
                             frame, self.negative.t_ns if outcome is Outcome.OBSERVED else None,
                             reason)
        self.done = True
        self.session.active = None
        self.session.last_terminal = time
        if outcome is Outcome.OBSERVED:
            self.session.last_observed_frame = frame
        self.session.broken |= broken
        self.diagnostics.update(fault=detail, fault_ns=time if reason else None)
        return result

    def _invalid(self, reason, detail, time, broken=True):
        if not integer(time) or not self.applied_ns < time <= self.spec.deadline_ns:
            self._fail(reason, detail, time)
        return self._finish(Outcome.INVALID, time, reason=reason, detail=detail, broken=broken)

    def _ready(self):
        if self.done or self.applied_ns is None:
            raise RuntimeError("observer is not active")

    def feed(self, sample):
        self._ready()
        time = sample.t_ns if isinstance(sample, Sample) else None
        if not integer(time) or not self.applied_ns < time <= self.spec.deadline_ns:
            return self._invalid(Reason.STALE_SAMPLE, "sample outside observation window", time)
        issue = self.session._check(self.spec, sample)
        if issue:
            return self._invalid(*issue, time)
        if time - self.session.last_sample.t_ns > self.spec.max_sample_gap_ns:
            return self._invalid(Reason.STALE_SAMPLE, "acquisition gap exceeds bound", time)
        previous_frame = self.session.last_frame.frame_id
        self.session._accept(sample)
        decision = self.session.detector.classify(self.spec, self.baseline, sample)
        if decision is Decision.NEGATIVE:
            self.negative = sample
            self.post_negative = True
            self.diagnostics["last_negative_ns"] = time
            return None
        if decision is Decision.POSITIVE:
            if (sample.frame_id <= previous_frame or sample.frame_id <= self.negative.frame_id
                    or sample.frame_id <= self.session.last_observed_frame):
                return self._invalid(Reason.STALE_SAMPLE, "positive repeats frame identity", time)
            return self._finish(Outcome.OBSERVED, time, frame=sample.frame_id)
        if decision is Decision.AMBIGUOUS:
            return self._invalid(Reason.AMBIGUOUS, "ambiguous content", time, broken=False)
        return self._invalid(Reason.OTHER, "unknown detector decision", time)

    def close_at_deadline(self):
        self._ready()
        deadline = self.spec.deadline_ns
        tail = deadline - self.negative.t_ns
        self.diagnostics["tail_gap_ns"] = tail
        if not self.post_negative:
            return self._invalid(Reason.MISSING_FRAME, "no post-application negative", deadline)
        if tail > self.spec.max_sample_gap_ns:
            return self._invalid(Reason.STALE_SAMPLE, "deadline gap exceeds bound", deadline)
        return self._finish(Outcome.TIMEOUT, deadline)


class V1Projector:
    def project(self, report, config, *, dropped_events):
        require(isinstance(report, SessionReport) and report.origin == "synthetic"
                and report.clock == "synthetic_ns", "non-synthetic report")
        require(integer(dropped_events) and dropped_events == 0, "lost or invalid events")
        require(not report.unrecordable_attempts, "unrecordable attempts cannot project")
        require(isinstance(config, Mapping), "invalid config mapping")
        config = dict(config)
        validate_config(config)
        require(isinstance(report.status, SessionStatus) and type(report.cleanup_confirmed) is bool
                and type(report.results) is tuple and type(report.unattempted_trial_ids) is tuple
                and type(report.unrecordable_attempts) is tuple
                and (report.detail is None or type(report.detail) is str), "invalid report metadata")
        if report.status is SessionStatus.COMPLETE:
            require(report.cleanup_confirmed and not report.unattempted_trial_ids,
                    "incomplete complete report")
        if report.status is SessionStatus.CANCELLED:
            require(report.cleanup_confirmed, "cancelled report lacks confirmed cleanup")
        seen = set()
        for trial_id in report.unattempted_trial_ids:
            require(integer(trial_id, 1) and trial_id not in seen, "invalid/duplicate report ID")
            seen.add(trial_id)
        trials = []
        for record in report.results:
            require(isinstance(record, TrialResult) and integer(record.trial_id, 1)
                    and record.trial_id not in seen, "invalid/duplicate report ID")
            seen.add(record.trial_id)
            terminal = {"t_ns": record.terminal_ns}
            if record.outcome is Outcome.OBSERVED:
                require(record.reason is None, "observed result has invalid reason")
                terminal.update(kind="frame_observed", frame_id=record.frame_id,
                                previous_negative_ns=record.previous_negative_ns)
            else:
                require(record.frame_id is None and record.previous_negative_ns is None,
                        "unexpected observation fields")
                if record.outcome is Outcome.TIMEOUT:
                    require(record.reason is None, "timeout result has invalid reason")
                    terminal.update(kind="timeout")
                elif record.outcome is Outcome.INVALID:
                    require(isinstance(record.reason, Reason), "invalid reason")
                    terminal.update(kind="invalid", reason=record.reason.value)
                else:
                    raise ValueError("invalid outcome")
            trials.append({"trial_id": record.trial_id, "outcome": record.outcome.value,
                           "events": [{"kind": "stimulus_applied", "t_ns": record.applied_ns}, terminal]})
        if not trials:
            return None
        return validate({"schema_version": 1, "origin": "synthetic", "clock": "synthetic_ns",
                         "config": config, "dropped_events": dropped_events, "trials": trials})


@dataclass(frozen=True)
class ReplayResult:
    trace: dict
    diagnostics: tuple


def _parse_sample(raw):
    fields(raw, "trial_id sample_id frame_id t_ns status payload_hex", "sample")
    payload = raw["payload_hex"]
    require(type(payload) is str and len(payload) <= 1024 and len(payload) % 2 == 0
            and all(c in "0123456789abcdef" for c in payload), "invalid payload_hex")
    return Sample(raw["trial_id"], raw["sample_id"], raw["frame_id"], raw["t_ns"],
                  SampleStatus(raw["status"]), bytes.fromhex(payload))


def _parse_trial(raw, gap):
    fields(raw, "trial_id stimulus stimulus_at_ns deadline_ns applied_ns neutralized baseline samples",
           "fixture trial")
    stimulus = raw["stimulus"]
    require(type(stimulus) is dict, "invalid stimulus")
    if set(stimulus) == {"button"}:
        value = ButtonStimulus(Button(stimulus["button"]))
    else:
        fields(stimulus, "control x y", "stick stimulus")
        value = StickStimulus(StickControl(stimulus["control"]), stimulus["x"], stimulus["y"])
    spec = TrialSpec(raw["trial_id"], value, raw["stimulus_at_ns"], raw["deadline_ns"], gap)
    require(integer(raw["applied_ns"]) and raw["neutralized"] is True, "invalid application/reset")
    require(type(raw["samples"]) is list, "samples must be an array")
    return spec, raw["applied_ns"], _parse_sample(raw["baseline"]), tuple(map(_parse_sample, raw["samples"]))


def replay(fixture):
    """Replay explicit recorded synthetic attempts; reject incomplete/inconsistent recordings."""
    fields(fixture, "schema_version origin clock config trials", "fixture")
    require(type(fixture["schema_version"]) is int and fixture["schema_version"] == 1
            and fixture["origin"] == "synthetic" and fixture["clock"] == "synthetic_ns",
            "unsupported synthetic fixture")
    config = fixture["config"]
    validate_config(config)
    require(type(fixture["trials"]) is list and bool(fixture["trials"]), "no fixture trials")
    parsed = [_parse_trial(raw, config["max_sample_gap_ns"]) for raw in fixture["trials"]]
    session = ReplayObserverFactory(SignalDetector())()
    results, diagnostics = [], []
    for spec, applied_ns, baseline, samples in parsed:
        try:
            observer = session.prepare(spec, baseline)
            observer.start(applied_ns)
            result = None
            for sample in samples:
                require(result is None, "trailing sample after terminal result")
                result = observer.feed(sample)
            if result is None:
                result = observer.close_at_deadline()
        except (ObservationRejected, ObservationFailed) as error:
            raise ValueError(f"trial {spec.trial_id}: {error.reason.value}: {error}; "
                             f"fault_ns={getattr(error, 'fault_ns', None)}; no trace") from error
        results.append(result)
        diagnostics.append({"trial_id": spec.trial_id, **observer.diagnostics})
    # Explicit fixture reset assertions, not a live cleanup operation.
    report = SessionReport(SessionStatus.COMPLETE, tuple(results), (), (), True, None)
    trace = V1Projector().project(report, config, dropped_events=0)
    return ReplayResult(trace, tuple(diagnostics))
