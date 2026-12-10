"""Versioned trace validation and a deliberately synthetic latency model."""
import random


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(obj, expected, label):
    require(type(obj) is dict and set(obj) == set(expected.split()),
            f"{label}: unexpected or missing fields")


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


def validate_config(config):
    fields(config, "seed fps_cap refresh_millihz max_sample_gap_ns target firmware model output_mode observer revision vrr hdr",
           "config")
    require(type(config["seed"]) is int, "invalid seed")
    require(config["fps_cap"] is None or integer(config["fps_cap"], 1), "invalid fps_cap")
    for key in ("refresh_millihz", "max_sample_gap_ns"):
        require(integer(config[key], 1), f"invalid {key}")
    for key in ("target", "firmware", "model", "output_mode", "observer", "revision"):
        require(type(config[key]) is str and bool(config[key].strip()), f"invalid {key}")
    for key in ("vrr", "hdr"):
        require(type(config[key]) is bool, f"invalid {key}")


def validate(trace):
    fields(trace, "schema_version origin clock config dropped_events trials", "trace")
    require(type(trace["schema_version"]) is int and trace["schema_version"] == 1,
            "unsupported schema")
    origin = trace["origin"]
    require(origin == "synthetic", "v1 supports synthetic origin only")
    require(trace["clock"] == "synthetic_ns", "clock/origin mismatch")
    require(integer(trace["dropped_events"]) and trace["dropped_events"] == 0,
            "lost or invalid events")
    config = trace["config"]
    validate_config(config)
    require(type(trace["trials"]) is list and bool(trace["trials"]), "no trials")
    seen = set()
    last_end = -1
    last_frame = -1
    for trial in trace["trials"]:
        fields(trial, "trial_id outcome events", "trial")
        trial_id = trial["trial_id"]
        require(integer(trial_id, 1) and trial_id not in seen, "invalid/duplicate trial ID")
        seen.add(trial_id)
        events = trial["events"]
        require(type(events) is list and len(events) == 2, "invalid event count")
        start, end = events
        fields(start, "kind t_ns", "stimulus")
        require(start["kind"] == "stimulus_applied", "missing stimulus")
        require(integer(start["t_ns"]) and start["t_ns"] > last_end,
                "invalid stimulus time or overlapping trials")
        require(type(end) is dict, "invalid terminal event")
        if trial["outcome"] == "observed":
            fields(end, "kind t_ns frame_id previous_negative_ns", "observation")
            require(end["kind"] == "frame_observed", "missing observation")
            require(integer(end["frame_id"]) and end["frame_id"] > last_frame,
                    "invalid/non-increasing frame identity")
            last_frame = end["frame_id"]
            require(integer(end["previous_negative_ns"]) and integer(end["t_ns"])
                    and last_end < end["previous_negative_ns"] < end["t_ns"]
                    and end["t_ns"] - end["previous_negative_ns"] <= config["max_sample_gap_ns"],
                    "invalid, stale or oversized observation interval")
        elif trial["outcome"] == "timeout":
            fields(end, "kind t_ns", "timeout")
            require(end["kind"] == "timeout", "missing timeout")
        elif trial["outcome"] == "invalid":
            fields(end, "kind t_ns reason", "invalid observation")
            require(end["kind"] == "invalid", "missing invalid observation")
            require(end["reason"] in ("ambiguous", "missing_frame", "stale_sample", "other"),
                    "invalid reason")
        else:
            raise ValueError("invalid outcome")
        require(integer(end["t_ns"]) and end["t_ns"] > start["t_ns"],
                "nonpositive latency or invalid timestamp")
        last_end = end["t_ns"]
    return trace


def simulate(trials=100, seed=42, fps=30, refresh_hz=60):
    """Known synthetic model: random phase, 4 game frames, refresh observation."""
    require(integer(trials, 1) and trials <= 100_000, "trials must be 1..100000")
    require(type(seed) is int, "seed must be integer")
    for rate in (fps, refresh_hz):
        require(integer(rate, 1) and rate <= 1000, "rate must be 1..1000")
    rng = random.Random(seed)
    game_ns = 1_000_000_000 // fps
    refresh_ns = 1_000_000_000 // refresh_hz
    records = []
    cursor = refresh_ns
    for index in range(trials):
        stimulus = cursor + rng.randrange(game_ns)
        # Model only, not a RAGE or PS5 implementation.
        ready = ((stimulus // game_ns) + 4) * game_ns
        frame = (ready + refresh_ns - 1) // refresh_ns
        positive = frame * refresh_ns
        records.append({
            "trial_id": index + 1,
            "outcome": "observed",
            "events": [
                {"kind": "stimulus_applied", "t_ns": stimulus},
                {"kind": "frame_observed", "t_ns": positive, "frame_id": frame,
                 "previous_negative_ns": positive - refresh_ns},
            ],
        })
        # Leave room for a fresh negative sample after the preceding trial.
        cursor = positive + max(2 * game_ns, refresh_ns + 1)
    return validate({
        "schema_version": 1, "origin": "synthetic", "clock": "synthetic_ns",
        "dropped_events": 0,
        "config": {"seed": seed, "fps_cap": fps, "refresh_millihz": refresh_hz * 1000,
                   "max_sample_gap_ns": refresh_ns,
                   "target": "synthetic", "firmware": "none", "model": "simulator",
                   "output_mode": "synthetic", "observer": "synthetic",
                   "revision": "model-v2", "vrr": False, "hdr": False},
        "trials": records,
    })


def nearest_rank(values, percentile):
    require(type(percentile) is int and 1 <= percentile <= 100,
            "percentile must be an integer in [1, 100]")
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) * percentile + 99) // 100
    return ordered[rank - 1]


def summarize(trace):
    validate(trace)
    upper, lower, widths = [], [], []
    counts = {"observed": 0, "timeout": 0, "invalid": 0}
    for trial in trace["trials"]:
        counts[trial["outcome"]] += 1
        if trial["outcome"] != "observed":
            continue
        start, end = trial["events"]
        upper.append(end["t_ns"] - start["t_ns"])
        lower.append(max(0, end["previous_negative_ns"] - start["t_ns"]))
        widths.append(end["t_ns"] - end["previous_negative_ns"])
    percentiles = (50, 95, 99)
    attempted = len(trace["trials"])
    return {
        "origin": trace["origin"], "clock": trace["clock"],
        "attempted": attempted, "observed": counts["observed"],
        "timeouts": counts["timeout"], "invalid": counts["invalid"],
        "observed_fraction": counts["observed"] / attempted,
        "timeout_fraction": counts["timeout"] / attempted,
        "invalid_fraction": counts["invalid"] / attempted,
        "all_attempts_observed": counts["observed"] == attempted,
        "quantile_population": "observed_only",
        "observed_only_upper_latency_ns": {f"p{p}": nearest_rank(upper, p) for p in percentiles},
        "observed_only_lower_bound_ns": {f"p{p}": nearest_rank(lower, p) for p in percentiles},
        "observed_only_mean_sample_interval_ns": sum(widths) // len(widths) if widths else None,
    }
