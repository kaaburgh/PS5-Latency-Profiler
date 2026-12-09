"""Offline P3 compile-probe checks; synthetic object headers only."""
import struct
import unittest

from research.p3_probe import inspect_object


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
