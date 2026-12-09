"""Shared synthetic-only interface declarations for C1.

Records are immutable transport values, not validators or runtime implementations.
P1 and P2 must enforce the normative rules in docs/C1_CONTRACT.md.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Literal, Protocol


class SampleStatus(str, Enum):
    OK = "ok"
    MISSING = "missing"
    OVERWRITTEN = "overwritten"


class Decision(str, Enum):
    NEGATIVE = "negative"
    POSITIVE = "positive"
    AMBIGUOUS = "ambiguous"


class Outcome(str, Enum):
    OBSERVED = "observed"
    TIMEOUT = "timeout"
    INVALID = "invalid"


class InvalidReason(str, Enum):
    AMBIGUOUS = "ambiguous"
    MISSING_FRAME = "missing_frame"
    STALE_SAMPLE = "stale_sample"
    OTHER = "other"


class SessionStatus(str, Enum):
    COMPLETE = "complete"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Stimulus:
    x: int
    y: int


@dataclass(frozen=True, slots=True)
class TrialSpec:
    trial_id: int
    stimulus: Stimulus
    stimulus_at_ns: int
    deadline_ns: int
    max_sample_gap_ns: int


@dataclass(frozen=True, slots=True)
class Sample:
    trial_id: int
    sample_id: int
    frame_id: int | None
    t_ns: int
    status: SampleStatus
    payload: bytes


@dataclass(frozen=True, slots=True)
class TrialResult:
    trial_id: int
    outcome: Outcome
    applied_ns: int
    terminal_ns: int
    frame_id: int | None
    previous_negative_ns: int | None
    reason: InvalidReason | None


@dataclass(frozen=True, slots=True)
class UnrecordableAttempt:
    trial_id: int
    applied_ns: int | None
    detail: str


@dataclass(frozen=True, slots=True)
class SessionReport:
    status: SessionStatus
    results: tuple[TrialResult, ...]
    unattempted_trial_ids: tuple[int, ...]
    unrecordable_attempts: tuple[UnrecordableAttempt, ...]
    cleanup_confirmed: bool
    detail: str | None
    origin: Literal["synthetic"] = field(default="synthetic", init=False)
    clock: Literal["synthetic_ns"] = field(default="synthetic_ns", init=False)


class Cancellation(Protocol):
    def requested(self) -> bool: ...


class Clock(Protocol):
    def now_ns(self) -> int: ...
    def wait_until_ns(self, deadline_ns: int, cancellation: Cancellation) -> None: ...


class Backend(Protocol):
    def apply(self, stimulus: Stimulus, deadline_ns: int,
              cancellation: Cancellation) -> int: ...
    def sample(self, trial_id: int, deadline_ns: int,
               cancellation: Cancellation) -> Sample: ...
    def neutralize(self, deadline_ns: int) -> None: ...


class Detector(Protocol):
    def classify(self, spec: TrialSpec, baseline: Sample, sample: Sample) -> Decision: ...


class Session(Protocol):
    def run(self, specs: tuple[TrialSpec, ...], cancellation: Cancellation) -> SessionReport: ...
