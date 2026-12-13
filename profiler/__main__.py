"""Dependency-free CLI. No hardware/network operations."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from .trace import simulate, summarize, validate
from .replay import replay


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


def write_trace(path, trace):
    """Publish a complete file without replacing existing evidence (POSIX filesystem)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".trace-", suffix=".tmp", delete=False) as handle:
            tmp = Path(handle.name)
            json.dump(trace, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(tmp, path)
        except FileExistsError as error:
            raise ValueError(f"refusing to overwrite existing evidence file {path}; "
                             "choose a new --output") from error
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    sim = commands.add_parser("simulate")
    sim.add_argument("--output", required=True)
    sim.add_argument("--trials", type=int, default=100)
    sim.add_argument("--seed", type=int, default=42)
    sim.add_argument("--fps", type=int, default=30)
    sim.add_argument("--refresh-hz", type=int, default=60)
    recorded = commands.add_parser("replay")
    recorded.add_argument("path")
    recorded.add_argument("--output", required=True)
    for name in ("validate", "summarize"):
        commands.add_parser(name).add_argument("path")
    args = parser.parse_args(argv)
    try:
        if args.command == "simulate":
            trace = simulate(args.trials, args.seed, args.fps, args.refresh_hz)
            path = Path(args.output)
            write_trace(path, trace)
            result = {"origin": trace["origin"], "output": str(path),
                      "trials": len(trace["trials"])}
        elif args.command == "replay":
            recorded = replay(read_trace(args.path))
            path = Path(args.output)
            write_trace(path, recorded.trace)
            result = {"origin": "synthetic", "output": str(path),
                      "trials": len(recorded.trace["trials"]),
                      "diagnostics": recorded.diagnostics}
        else:
            trace = read_trace(args.path)
            validate(trace)
            result = (summarize(trace) if args.command == "summarize"
                      else {"valid": True, "origin": trace["origin"]})
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError, RecursionError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
