"""Offline P3 compile-probe checks; synthetic object headers only."""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest

from research.p3_probe import inspect_object, compiler_identity


def header():
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    return struct.pack("<16sHHIQQQIHHHHHH", ident, 1, 62, 1,
                       0, 0, 0, 0, 64, 0, 0, 64, 0, 0)


class ObjectHeaderTests(unittest.TestCase):
    def test_x86_64_relocatable(self):
        self.assertEqual(inspect_object(header()),
                         {"class": "ELF64", "byte_order": "little", "type": "REL",
                          "machine": "x86_64"})

    def test_reject_wrong_format(self):
        original = header()
        for name, blob in [
            ("truncated", original[:63]),
            ("magic", b"NOPE" + original[4:]),
            ("32-bit", original[:4] + b"\x01" + original[5:]),
            ("big endian", original[:5] + b"\x02" + original[6:]),
            ("ident version", original[:6] + b"\x00" + original[7:]),
            ("executable", original[:16] + b"\x02\x00" + original[18:]),
            ("arm64", original[:18] + b"\xb7\x00" + original[20:]),
            ("header version", original[:20] + bytes(4) + original[24:]),
            ("header size", original[:52] + bytes(2) + original[54:]),
        ]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                inspect_object(blob)

class CompilerIdentityTests(unittest.TestCase):
    def test_hash_resolved_binary_preserve_invocation_path(self):
        with tempfile.TemporaryDirectory() as temp:
            binary = Path(temp) / "clang-18"
            binary.write_bytes(b"synthetic compiler fixture")
            alias = Path(temp) / "clang"
            alias.symlink_to(binary.name)
            identity = compiler_identity(alias)
            self.assertEqual(identity, {
                "compiler_path": str(alias),
                "compiler_resolved_path": str(binary.resolve()),
                "compiler_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
            })
            binary.write_bytes(b"changed")
            self.assertNotEqual(compiler_identity(alias)["compiler_sha256"],
                                identity["compiler_sha256"])

    def test_invalid_compiler_path(self):
        with tempfile.TemporaryDirectory() as temp:
            for path in ("clang", Path(temp), Path(temp) / "missing"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    compiler_identity(path)
