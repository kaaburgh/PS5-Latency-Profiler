"""C1 contract acceptance tests; synthetic examples only."""
import unittest
from dataclasses import FrozenInstanceError
from typing import get_type_hints

from profiler.contracts import (
    Clock, Backend, Detector, Session, Cancellation, Sample, TrialSpec,
    Stimulus, SampleStatus, Decision, Outcome, InvalidReason, TrialResult,
    SessionReport, SessionStatus,
)
from profiler.trace import simulate, validate, summarize


class ContractTests(unittest.TestCase):
    def test_public_signatures(self):
        for protocol, method, result in (
            (Clock, "now_ns", int),
            (Cancellation, "requested", bool),
            (Backend, "apply", int),
            (Backend, "sample", Sample),
            (Backend, "neutralize", type(None)),
            (Detector, "classify", Decision),
            (Session, "run", SessionReport),
        ):
            with self.subTest(protocol=protocol, method=method):
                self.assertIs(get_type_hints(getattr(protocol, method))["return"], result)

    def test_value_records_and_distinct_identities(self):
        spec = TrialSpec(1, Stimulus(100, 0), 10, 30, 5)
        first = Sample(1, 1, 7, 9, SampleStatus.OK, b"0")
        repeated_frame = Sample(1, 2, 7, 10, SampleStatus.OK, b"0")
        self.assertEqual(first.frame_id, repeated_frame.frame_id)
        self.assertNotEqual(first.sample_id, repeated_frame.sample_id)
        self.assertEqual(spec.deadline_ns, 30)
        with self.assertRaises(FrozenInstanceError):
            first.sample_id = 9

    def test_outcome_vocabulary_and_v1_examples(self):
        self.assertEqual({x.value for x in Outcome}, {"observed", "timeout", "invalid"})
        self.assertEqual({x.value for x in InvalidReason},
                         {"ambiguous", "missing_frame", "stale_sample", "other"})
        self.assertEqual({x.value for x in Decision}, {"negative", "positive", "ambiguous"})
        self.assertEqual({x.value for x in SessionStatus}, {"complete", "cancelled", "failed"})
        records = (
            TrialResult(1, Outcome.OBSERVED, 10, 14, 7, 9, None),
            TrialResult(2, Outcome.TIMEOUT, 20, 30, None, None, None),
            TrialResult(3, Outcome.INVALID, 40, 45, None, None, InvalidReason.AMBIGUOUS),
        )
        trace = simulate(1)
        trace["config"]["max_sample_gap_ns"] = 5
        # Explicit test-only projection; P1/P2 own the production conversion.
        trace["trials"] = []
        for record in records:
            terminal = {"t_ns": record.terminal_ns}
            if record.outcome is Outcome.OBSERVED:
                terminal.update(kind="frame_observed", frame_id=record.frame_id,
                                previous_negative_ns=record.previous_negative_ns)
            elif record.outcome is Outcome.TIMEOUT:
                terminal.update(kind="timeout")
            else:
                terminal.update(kind="invalid", reason=record.reason.value)
            trace["trials"].append({
                "trial_id": record.trial_id, "outcome": record.outcome.value,
                "events": [{"kind": "stimulus_applied", "t_ns": record.applied_ns}, terminal],
            })
        validate(trace)
        result = summarize(trace)
        self.assertEqual((result["observed"], result["timeouts"], result["invalid"]), (1, 1, 1))
        self.assertEqual(result["observed_only_lower_bound_ns"]["p50"], 0)

if __name__ == "__main__":
    unittest.main()
