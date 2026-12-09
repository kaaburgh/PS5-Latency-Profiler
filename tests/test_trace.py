import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from profiler.trace import nearest_rank, simulate, summarize, validate


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.trace = simulate(10, 42)

    def test_seed_deterministic(self):
        self.assertEqual(self.trace, simulate(10, 42))
        self.assertNotEqual(self.trace, simulate(10, 43))

    def test_observation_bounds(self):
        result = summarize(self.trace)
        self.assertEqual(result["origin"], "synthetic")
        self.assertEqual(result["attempted"], 10)
        self.assertEqual(result["observed"], 10)
        self.assertEqual(result["timeouts"], 0)
        self.assertEqual(result["mean_sample_interval_ns"], 1_000_000_000 // 60)
        for p in ("p50", "p95", "p99"):
            self.assertLessEqual(result["lower_observation_bound_ns"][p],
                                 result["upper_observation_latency_ns"][p])

    def test_known_percentile(self):
        self.assertEqual(nearest_rank([4, 1, 3, 2], 50), 2)
        self.assertEqual(nearest_rank([4, 1, 3, 2], 95), 4)
        self.assertIsNone(nearest_rank([], 99))

    def test_timeout_preserved(self):
        trial = self.trace["trials"][-1]
        trial["outcome"] = "timeout"
        trial["events"][1] = {"kind": "timeout", "t_ns": trial["events"][0]["t_ns"] + 1}
        result = summarize(self.trace)
        self.assertEqual((result["attempted"], result["observed"], result["timeouts"]),
                         (10, 9, 1))

    def test_all_timeouts(self):
        for trial in self.trace["trials"]:
            trial["outcome"] = "timeout"
            trial["events"][1] = {"kind": "timeout", "t_ns": trial["events"][0]["t_ns"] + 1}
        result = summarize(self.trace)
        self.assertEqual(result["timeouts"], 10)
        self.assertIsNone(result["upper_observation_latency_ns"]["p50"])

    def test_invalid_traces(self):
        mutations = [
            lambda t: t.update(schema_version=True),
            lambda t: t.update(origin="hardware"),
            lambda t: t.update(dropped_events=1),
            lambda t: t.update(trials=[]),
            lambda t: t.update(extra="bad"),
            lambda t: t["config"].update(fps=True),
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
            self.assertEqual(self.invoke(*args).returncode, 2)
            self.assertEqual(Path(path).read_bytes(), original)
            self.assertEqual(self.invoke("validate", path).returncode, 0)
            result = self.invoke("summarize", path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["observed"], 5)

    def test_malformed_and_duplicate_json(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.json"
            for data in ("{", '{"origin":"synthetic","origin":"hardware"}'):
                path.write_text(data, encoding="utf-8")
                result = self.invoke("validate", str(path))
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
