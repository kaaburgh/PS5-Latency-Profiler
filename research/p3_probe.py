"""Offline compile-only probe using an explicitly trusted local compiler."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

TARGET = "x86_64-sie-ps5"
FLAGS = ("--no-default-config", f"--target={TARGET}", "-std=c11", "-ffreestanding",
         "-fno-builtin", "-fPIC", "-fno-stack-protector", "-O2", "-Wall", "-Wextra",
         "-Werror", "-c", "probe.c", "-o", "probe.o")


def inspect_object(data):
    """Check only ELF identification/header fields, not target ABI or sections."""
    if len(data) < 64 or data[:7] != b"\x7fELF\x02\x01\x01":
        raise ValueError("expected a complete ELF64 little-endian v1 header")
    kind, machine, version = struct.unpack_from("<HHI", data, 16)
    header_size = struct.unpack_from("<H", data, 52)[0]
    if (kind, machine, version, header_size) != (1, 62, 1, 64):
        raise ValueError("expected x86-64 ELF relocatable object, v1, 64-byte header")
    return {"class": "ELF64", "byte_order": "little", "type": "REL", "machine": "x86_64"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def compiler_identity(compiler):
    """Fingerprint the selected executable without changing its invocation name."""
    compiler = Path(compiler)
    if not compiler.is_absolute() or not compiler.is_file():
        raise ValueError("provide an absolute path to a trusted installed Clang")
    resolved = compiler.resolve(strict=True)
    with resolved.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    return {"compiler_path": str(compiler), "compiler_resolved_path": str(resolved),
            "compiler_sha256": digest}


def run_probe(compiler):
    compiler = Path(compiler)
    identity = compiler_identity(compiler)
    version = subprocess.run([str(compiler), "--version"], check=True,
                             capture_output=True, text=True, timeout=30).stdout.strip()
    source = Path(__file__).with_name("p3") / "probe.c"
    source_bytes = source.read_bytes()
    outputs = []
    with tempfile.TemporaryDirectory(prefix="ps5-p3-") as temp:
        for name in ("one", "two"):
            work = Path(temp) / name
            work.mkdir()
            (work / "probe.c").write_bytes(source_bytes)
            subprocess.run([str(compiler), *FLAGS], cwd=work, check=True,
                           capture_output=True, text=True, timeout=30)
            outputs.append((work / "probe.o").read_bytes())
    if compiler_identity(compiler) != identity:
        raise ValueError("compiler identity changed during probe")
    info = inspect_object(outputs[0])
    inspect_object(outputs[1])
    if outputs[0] != outputs[1]:
        raise ValueError("two compile-only outputs differ")
    return {"origin": "synthetic", "scope": "compile_only_no_sdk", "target": TARGET,
            **identity, "compiler_version": version, "flags": list(FLAGS),
            "source_sha256": sha256(source_bytes), "object_sha256": sha256(outputs[0]),
            "object_bytes": len(outputs[0]), "identical_rebuild": True, "header": info}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", required=True, help="absolute path to reviewed local Clang")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(run_probe(args.compiler), indent=2, sort_keys=True))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"probe failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
