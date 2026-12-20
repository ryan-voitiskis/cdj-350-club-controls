# SPDX-License-Identifier: GPL-2.0-only
"""Checks that need neither firmware nor a connected player."""

import csv
import unittest
from pathlib import Path

import build
import lzss


class BuildTests(unittest.TestCase):
    def test_reject_foreign_files(self):
        with self.assertRaises(ValueError):
            build.build(b"CDJ-350 MAIN")
        with self.assertRaises(ValueError):
            build.verify(b"1.16")

    def test_length_and_checksum(self):
        block = bytes.fromhex("00000003 010203 0009")
        self.assertEqual(build.checked_stream(block, 0), b"\x01\x02\x03")
        for broken in (block[:-1], block[:-1] + b"\x08"):
            with self.assertRaises(ValueError):
                build.checked_stream(broken, 0)

    def test_overlapping_match(self):
        # One literal 'A', then five bytes copied from ring position 0xFEE.
        stream = bytes.fromhex("01 41 ee f2")
        self.assertEqual(lzss.decode(stream), b"AAAAAA")
        self.assertEqual(lzss.encode(stream, b"AAAAAA"), stream)
        self.assertEqual(lzss.decode(lzss.encode(stream, b"AAABAA")), b"AAABAA")

    def test_profiles(self):
        directory = Path(__file__).resolve().parents[1] / "mappings"
        for number in (1, 2):
            name = f"Deck {number} Club Controls"
            with (directory / f"{name}.midi.csv").open(newline="") as file:
                header, *buttons, state = csv.reader(file)
            self.assertEqual(header, ["@file", "1", name])
            self.assertTrue(all(len(row) == 15 for row in buttons + [state]))
            self.assertEqual(len(buttons), 6)
            for column, prefix in ((4, "90"), (5, "91")):
                self.assertEqual(
                    {row[1]: row[column] for row in buttons},
                    {
                        "CallPrev": prefix + "2E",
                        "CallNext": prefix + "26",
                        "BeatLoop4": prefix + "40",
                        "BeatLoop8": prefix + "41",
                        "LoopHalf": prefix + "42",
                        "LoopDouble": prefix + "43",
                    },
                )
            self.assertEqual(state[0], "GetLoopActive")
            self.assertEqual(state[9:11], ["9F04", "9F05"])
