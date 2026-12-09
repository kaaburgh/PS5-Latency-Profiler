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


def validate(trace):
    fields(trace, "schema_version origin clock config dropped_events trials", "trace")
    require(type(trace["schema_version"]) is int and trace["schema_version"] == 1,
            "unsupported schema")
    origin = trace["origin"]
    require(origin in ("synthetic", "hardware"), "invalid origin")
    require(trace["clock"] == ("synthetic_ns" if origin == "synthetic"
                              else "console_monotonic_ns"), "clock/origin mismatch")
    require(integer(trace["dropped_events"]) and trace["dropped_events"] == 0,
            "lost or invalid events")
    config = trace["config"]
    fields(config, "seed fps refresh_hz target firmware model output_mode observer revision vrr hdr",
           "config")
    require(type(config["seed"]) is int, "invalid seed")
    for key in ("fps", "refresh_hz"):
        require(integer(config[key], 1), f"invalid {key}")
    for key in ("target", "firmware", "model", "output_mode", "observer", "revision"):
        require(type(config[key]) is str and bool(config[key].strip()), f"invalid {key}")
        if origin == "hardware":
            require(config[key].strip().lower() not in ("none", "unknown", "synthetic",
                                                       "simulator", "n/a"),
                    f"missing hardware provenance: {key}")
    for key in ("vrr", "hdr"):
        require(type(config[key]) is bool, f"invalid {key}")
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
                    and end["previous_negative_ns"] < end["t_ns"],
                    "invalid observation interval")
        elif trial["outcome"] == "timeout":
            fields(end, "kind t_ns", "timeout")
            require(end["kind"] == "timeout", "missing timeout")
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
        cursor = positive + 2 * game_ns
    return validate({
        "schema_version": 1, "origin": "synthetic", "clock": "synthetic_ns",
        "dropped_events": 0,
        "config": {"seed": seed, "fps": fps, "refresh_hz": refresh_hz,
                   "target": "synthetic", "firmware": "none", "model": "simulator",
                   "output_mode": "synthetic", "observer": "synthetic",
                   "revision": "model-v1", "vrr": False, "hdr": False},
        "trials": records,
    })


def nearest_rank(values, percentile):
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) * percentile + 99) // 100
    return ordered[rank - 1]


def summarize(trace):
    validate(trace)
    upper, lower, widths = [], [], []
    for trial in trace["trials"]:
        if trial["outcome"] == "timeout":
            continue
        start, end = trial["events"]
        upper.append(end["t_ns"] - start["t_ns"])
        lower.append(max(0, end["previous_negative_ns"] - start["t_ns"]))
        widths.append(end["t_ns"] - end["previous_negative_ns"])
    percentiles = (50, 95, 99)
    return {
        "origin": trace["origin"], "clock": trace["clock"],
        "attempted": len(trace["trials"]), "observed": len(upper),
        "timeouts": len(trace["trials"]) - len(upper),
        "upper_observation_latency_ns": {f"p{p}": nearest_rank(upper, p) for p in percentiles},
        "lower_observation_bound_ns": {f"p{p}": nearest_rank(lower, p) for p in percentiles},
        "mean_sample_interval_ns": sum(widths) // len(widths) if widths else None,
    }
