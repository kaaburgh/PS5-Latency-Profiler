import copy
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from profiler.__main__ import write_trace
from profiler.trace import nearest_rank, simulate, summarize, validate


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.trace = simulate(10, 42)

    def test_seed_deterministic(self):
        self.assertEqual(self.trace, simulate(10, 42))
        self.assertNotEqual(self.trace, simulate(10, 43))

    def test_model_v2_golden(self):
        blob = json.dumps(self.trace, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(blob).hexdigest(),
                         "47d402edabc6f1fb25ff33fd99795249cb6acfd20321b57c0169570a2dd425d8")

    def test_observation_bounds(self):
        result = summarize(self.trace)
        self.assertEqual(result["origin"], "synthetic")
        self.assertEqual(result["attempted"], 10)
        self.assertEqual(result["observed"], 10)
        self.assertEqual(result["timeouts"], 0)
        self.assertEqual(result["observed_only_mean_sample_interval_ns"], 1_000_000_000 // 60)
        for p in ("p50", "p95", "p99"):
            self.assertLessEqual(result["observed_only_lower_bound_ns"][p],
                                 result["observed_only_upper_latency_ns"][p])

    def test_known_percentile(self):
        self.assertEqual(nearest_rank([4, 1, 3, 2], 50), 2)
        self.assertEqual(nearest_rank([4, 1, 3, 2], 95), 4)
        self.assertIsNone(nearest_rank([], 99))
        self.assertEqual(nearest_rank([1, 2, 3], 100), 3)
        for p in (0, -1, 101, True, 50.5):
            for values in ([], [1, 2, 3]):
                with self.subTest(p=p, values=values), self.assertRaises(ValueError):
                    nearest_rank(values, p)

    def test_timeout_preserved(self):
        trial = self.trace["trials"][-1]
        trial["outcome"] = "timeout"
        trial["events"][1] = {"kind": "timeout", "t_ns": trial["events"][0]["t_ns"] + 1}
        result = summarize(self.trace)
        self.assertEqual((result["attempted"], result["observed"], result["timeouts"]),
                         (10, 9, 1))

    def test_mixed_outcomes_are_conditional(self):
        trace = simulate(100, 42)
        for trial in trace["trials"][10:]:
            trial["outcome"] = "timeout"
            trial["events"][1] = {"kind": "timeout", "t_ns": trial["events"][0]["t_ns"] + 1}
        result = summarize(trace)
        self.assertEqual(result["observed_fraction"], 0.1)
        self.assertEqual(result["timeout_fraction"], 0.9)
        self.assertEqual(result["invalid_fraction"], 0)
        self.assertFalse(result["all_attempts_observed"])
        self.assertEqual(result["quantile_population"], "observed_only")
        self.assertEqual(result["observed_only_upper_latency_ns"],
                         summarize(simulate(10, 42))["observed_only_upper_latency_ns"])
        trial = trace["trials"][-1]
        trial["outcome"] = "invalid"
        trial["events"][1].update(kind="invalid", reason="missing_frame")
        result = summarize(trace)
        self.assertEqual((result["timeouts"], result["invalid"]), (89, 1))
        self.assertEqual(result["invalid_fraction"], 0.01)

    def test_all_timeouts(self):
        for trial in self.trace["trials"]:
            trial["outcome"] = "timeout"
            trial["events"][1] = {"kind": "timeout", "t_ns": trial["events"][0]["t_ns"] + 1}
        result = summarize(self.trace)
        self.assertEqual(result["timeouts"], 10)
        self.assertEqual(result["timeout_fraction"], 1)
        self.assertFalse(result["all_attempts_observed"])
        self.assertIsNone(result["observed_only_upper_latency_ns"]["p50"])

    def test_invalid_traces(self):
        mutations = [
            lambda t: t.update(schema_version=True),
            lambda t: t.update(origin="hardware"),
            lambda t: t.update(dropped_events=1),
            lambda t: t.update(trials=[]),
            lambda t: t.update(extra="bad"),
            lambda t: t["config"].update(fps_cap=True),
            lambda t: t["config"].update(refresh_millihz=0),
            lambda t: t["config"].update(max_sample_gap_ns=0),
            lambda t: t["trials"][1]["events"][1].update(previous_negative_ns=0),
            lambda t: t["trials"][0]["events"][1].update(previous_negative_ns=0),
            lambda t: t["trials"][1].update(trial_id=1),
            lambda t: t["trials"][1]["events"][0].update(t_ns=0),
            lambda t: t["trials"][0]["events"][1].update(previous_negative_ns=10**30),
            lambda t: t["trials"][0]["events"][1].update(t_ns=-1),
            lambda t: t["trials"][1]["events"][1].update(frame_id=0),
            lambda t: t["trials"][0].update(outcome="unknown"),
        ]
        for change in mutations:
            with self.subTest(change=change):
                trace = copy.deepcopy(self.trace)
                change(trace)
                with self.assertRaises(ValueError):
                    validate(trace)

    def test_synthetic_clock_gate_independent_of_origin(self):
        for clock in ("console_monotonic_ns", "", None):
            with self.subTest(clock=clock):
                trace = copy.deepcopy(self.trace)
                trace["clock"] = clock
                self.assertEqual(trace["origin"], "synthetic")
                for operation in (validate, summarize):
                    with self.assertRaisesRegex(ValueError, "clock/origin mismatch"):
                        operation(trace)

    def test_config_types_independently(self):
        cases = [("seed", "42"), ("seed", True)]
        for field in ("target", "firmware", "model", "output_mode", "observer", "revision"):
            cases.extend((field, value) for value in (" ", "", 123, None))
        for field in ("vrr", "hdr"):
            cases.extend((field, value) for value in (1, 0, "false", None))
        for field, value in cases:
            with self.subTest(field=field, value=value):
                trace = copy.deepcopy(self.trace)
                trace["config"][field] = value
                with self.assertRaisesRegex(ValueError, f"invalid {field}"):
                    validate(trace)

    def test_invalid_terminal_events(self):
        cases = [
            ("timeout", {"kind": "invalid"}, "missing timeout"),
            ("invalid", {"kind": "timeout", "reason": "other"}, "missing invalid observation"),
            ("invalid", {"kind": "invalid", "reason": "flaky"}, "invalid reason"),
            ("invalid", {"kind": "invalid", "reason": None}, "invalid reason"),
        ]
        for outcome, end, message in cases:
            with self.subTest(outcome=outcome, end=end):
                trace = copy.deepcopy(self.trace)
                trial = trace["trials"][-1]
                trial["outcome"] = outcome
                trial["events"][1] = dict(end, t_ns=trial["events"][0]["t_ns"] + 1)
                with self.assertRaisesRegex(ValueError, message):
                    validate(trace)

    def test_all_supported_invalid_reasons(self):
        for reason in ("ambiguous", "missing_frame", "stale_sample", "other"):
            with self.subTest(reason=reason):
                trace = copy.deepcopy(self.trace)
                trial = trace["trials"][-1]
                trial["outcome"] = "invalid"
                trial["events"][1] = {
                    "kind": "invalid", "reason": reason,
                    "t_ns": trial["events"][0]["t_ns"] + 1,
                }
                self.assertEqual(summarize(trace)["invalid"], 1)

    def test_contract_boundaries(self):
        def first(trace):
            return trace["trials"][0]

        def second(trace):
            return trace["trials"][1]

        def stale_equal_boundary(trace):
            # Widen the gap so only the preceding-terminal equality is invalid.
            trace["config"]["max_sample_gap_ns"] = 10**12
            second(trace)["events"][1]["previous_negative_ns"] = first(trace)["events"][1]["t_ns"]

        def zero_latency(trace):
            trial = trace["trials"][-1]
            trial["outcome"] = "timeout"
            trial["events"][1] = {"kind": "timeout", "t_ns": trial["events"][0]["t_ns"]}

        cases = [
            ("stimulus at preceding terminal", "invalid stimulus time",
             lambda t: second(t)["events"][0].update(t_ns=first(t)["events"][1]["t_ns"])),
            ("repeated frame ID", "invalid/non-increasing frame identity",
             lambda t: second(t)["events"][1].update(frame_id=first(t)["events"][1]["frame_id"])),
            ("negative sample at preceding terminal", "invalid, stale or oversized observation interval",
             stale_equal_boundary),
            ("zero-width interval", "invalid, stale or oversized observation interval",
             lambda t: first(t)["events"][1].update(previous_negative_ns=first(t)["events"][1]["t_ns"])),
            ("zero latency", "nonpositive latency or invalid timestamp", zero_latency),
            ("zero trial ID", "invalid/duplicate trial ID", lambda t: first(t).update(trial_id=0)),
            ("zero FPS cap", "invalid fps_cap", lambda t: t["config"].update(fps_cap=0)),
            ("wrong stimulus kind", "missing stimulus",
             lambda t: first(t)["events"][0].update(kind="stimulus")),
            ("wrong observation kind", "missing observation",
             lambda t: first(t)["events"][1].update(kind="frame")),
        ]
        for name, message, change in cases:
            with self.subTest(name=name):
                trace = copy.deepcopy(self.trace)
                change(trace)
                with self.assertRaisesRegex(ValueError, message):
                    validate(trace)

    def test_lower_bound_clamped_for_pre_stimulus_negative(self):
        trace = simulate(1, 42)
        start, end = trace["trials"][0]["events"]
        end.update(previous_negative_ns=start["t_ns"] - 1, t_ns=start["t_ns"] + 1)
        result = summarize(trace)
        for percentile in ("p50", "p95", "p99"):
            with self.subTest(percentile=percentile):
                self.assertEqual(result["observed_only_lower_bound_ns"][percentile], 0)
                self.assertEqual(result["observed_only_upper_latency_ns"][percentile], 1)
        self.assertEqual(result["observed_only_mean_sample_interval_ns"], 2)

    def test_relabelled_hardware_rejected(self):
        trace = copy.deepcopy(self.trace)
        trace.update(origin="hardware", clock="console_monotonic_ns")
        trace["config"].update(target="game", firmware="13.60", model="PS5",
                               observer="adapter", revision="abc")
        for operation in (validate, summarize):
            with self.assertRaisesRegex(ValueError, "synthetic origin only"):
                operation(trace)

    def test_fractional_refresh_and_uncapped_config(self):
        self.trace["config"].update(fps_cap=None, refresh_millihz=59940, vrr=True)
        validate(self.trace)
        self.trace["config"]["refresh_millihz"] = 119880
        validate(self.trace)

    def test_fresh_pre_stimulus_negative_allowed(self):
        trial = self.trace["trials"][0]
        start, end = trial["events"]
        end["previous_negative_ns"] = start["t_ns"] - 1
        end["t_ns"] = start["t_ns"] + 1
        validate(self.trace)

    def test_extreme_rate_combinations(self):
        for fps, hz in ((1000, 1), (1, 1000), (40, 120), (60, 59)):
            with self.subTest(fps=fps, hz=hz):
                validate(simulate(100, 42, fps, hz))

    def test_invalid_simulator_args(self):
        for args in ((0,), (100001,), (1, 42, 0), (1, 42, 30, 1001)):
            with self.assertRaises(ValueError):
                simulate(*args)


class CLITests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run([sys.executable, "-m", "profiler", *args],
                              capture_output=True, text=True, timeout=10)

    def test_end_to_end_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "trace.json")
            args = ("simulate", "--output", path, "--trials", "5")
            self.assertEqual(self.invoke(*args).returncode, 0)
            original = Path(path).read_bytes()
            refused = self.invoke(*args)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("choose a new --output", refused.stderr)
            self.assertEqual(Path(path).read_bytes(), original)
            self.assertEqual(list(Path(temp).iterdir()), [Path(path)])
            self.assertEqual(self.invoke("validate", path).returncode, 0)
            result = self.invoke("summarize", path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["observed"], 5)

    def test_malformed_and_duplicate_json(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.json"
            for data in ("{", '{"origin":"synthetic","origin":"hardware"}', "[" * 100_000):
                path.write_text(data, encoding="utf-8")
                result = self.invoke("validate", str(path))
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("Traceback", result.stderr)


    def test_failed_write_leaves_no_target_or_temp(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "trace.json"
            with patch("profiler.__main__.json.dump", side_effect=OSError("interrupted write")):
                with self.assertRaises(OSError):
                    write_trace(path, simulate(1))
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_smoke_twice_preserves_checkout_and_temp(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            checkout = Path(temp) / "checkout"
            checkout.mkdir()
            shutil.copy2(root / "Makefile", checkout)
            shutil.copytree(root / "profiler", checkout / "profiler",
                            ignore=shutil.ignore_patterns("__pycache__"))
            (checkout / "mp").mkdir()
            sentinel = checkout / "mp" / "sentinel"
            sentinel.write_text("untouched", encoding="utf-8")
            scratch = Path(temp) / "temp with space"
            scratch.mkdir()
            env = dict(os.environ, TMPDIR=str(scratch), PYTHONDONTWRITEBYTECODE="1")
            env.pop("MAKEFLAGS", None)
            env.pop("MAKELEVEL", None)
            env.pop("MFLAGS", None)
            for _ in range(2):
                result = subprocess.run(["make", "--no-print-directory", "smoke", f"PYTHON={sys.executable}"],
                                        cwd=checkout, env=env, capture_output=True,
                                        text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                output = json.loads(result.stdout.splitlines()[0])["output"]
                self.assertEqual(Path(output).parent.parent, scratch)
                self.assertEqual(sentinel.read_text(encoding="utf-8"), "untouched")
                self.assertEqual(list((checkout / "mp").iterdir()), [sentinel])
                self.assertEqual(list(scratch.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
