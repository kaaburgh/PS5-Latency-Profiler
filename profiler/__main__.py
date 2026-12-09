"""Dependency-free CLI. No hardware/network operations."""
import argparse
import json
from pathlib import Path
import sys

from .trace import simulate, summarize, validate


def read_trace(path):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=unique_pairs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    sim = commands.add_parser("simulate")
    sim.add_argument("--output", required=True)
    sim.add_argument("--trials", type=int, default=100)
    sim.add_argument("--seed", type=int, default=42)
    sim.add_argument("--fps", type=int, default=30)
    sim.add_argument("--refresh-hz", type=int, default=60)
    for name in ("validate", "summarize"):
        commands.add_parser(name).add_argument("path")
    args = parser.parse_args(argv)
    try:
        if args.command == "simulate":
            trace = simulate(args.trials, args.seed, args.fps, args.refresh_hz)
            path = Path(args.output)
            path.parent.mkdir(parents=True, exist_ok=True)
            # Refuse accidental overwrite of an existing evidence file.
            with path.open("x", encoding="utf-8") as handle:
                json.dump(trace, handle, indent=2, allow_nan=False)
                handle.write("\n")
            result = {"origin": trace["origin"], "output": str(path),
                      "trials": len(trace["trials"])}
        else:
            trace = read_trace(args.path)
            validate(trace)
            result = (summarize(trace) if args.command == "summarize"
                      else {"valid": True, "origin": trace["origin"]})
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
