# SPDX-License-Identifier: GPL-2.0-only
"""Build Club Controls from a local copy of the original Pioneer CDJ-350 1.14 update."""

import argparse
from hashlib import sha256
from pathlib import Path

import controls
import lzss

STOCK = "f3ded5970b11037a50041144a8d36bdb7f54534d001da63bdded05b71679c565"
TESTED = "b53349894edd1aa0785929b30e54cd1cc686f0d9221d99e86cb749a39b35c08e"
OUTPUT = Path("build/C350MAIN.UPD")
MAIN_LENGTH = 0x60020
LABEL = slice(0x60010, 0x60014)


def checked_stream(update: bytes, offset: int) -> bytes:
    """Read a length-prefixed block and check its 16-bit byte sum."""
    size = int.from_bytes(update[offset : offset + 4])
    end = offset + 4 + size
    if not size or end + 2 > len(update):
        raise ValueError(f"Bad block length at {offset:#x}")
    if sum(update[offset:end]) & 0xFFFF != int.from_bytes(update[end : end + 2]):
        raise ValueError(f"Bad block checksum at {offset:#x}")
    return update[offset + 4 : end]


def verify(update: bytes) -> None:
    if sha256(update).hexdigest() != TESTED:
        raise ValueError("File does not match the tested Club Controls build")


def build(stock: bytes) -> bytes:
    if sha256(stock).hexdigest() != STOCK:
        raise ValueError("Expected the unmodified C350MAIN.UPD from Pioneer CDJ-350 1.14")

    stream = checked_stream(stock, MAIN_LENGTH)
    original = lzss.decode(stream)
    if len(original) != 0x38FFE0 or lzss.encode(stream, original) != stream:
        raise ValueError("Stock MAIN failed the compression round trip")
    edited = controls.patch(original)
    if len(edited) != len(original) or edited[: lzss.RING] != original[: lzss.RING]:
        raise ValueError("Patch changed MAIN length or initial compression window")

    header = bytearray(stock[:MAIN_LENGTH])
    header[LABEL] = b"1.16"
    packed = lzss.encode(stream, edited)
    body = len(packed).to_bytes(4) + packed
    checksum = (sum(body) & 0xFFFF).to_bytes(2)
    update = bytes(header) + body + checksum + bytes(0x10000)

    if len(update) >= 0x3F0000 or update[:0x60000] != stock[:0x60000]:
        raise ValueError("Update crosses the settings boundary or changes the boot region")
    checked_stream(update, 0x20000)
    if lzss.decode(checked_stream(update, MAIN_LENGTH)) != edited:
        raise ValueError("Patched MAIN failed the compression round trip")
    verify(update)
    return update


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="extracted C350MAIN.UPD")
    parser.add_argument("--verify", action="store_true", help="check a built copy without writing")
    args = parser.parse_args()
    try:
        data = args.file.read_bytes()
        if args.verify:
            verify(data)
            path = args.file
        else:
            data = build(data)
            OUTPUT.parent.mkdir(exist_ok=True)
            with OUTPUT.open("xb") as dest:
                dest.write(data)
            verify(OUTPUT.read_bytes())
            path = OUTPUT
    except FileExistsError:
        parser.error(f"Output already exists. Refusing to overwrite {OUTPUT}")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Verified Club Controls v0.1.0 (player label 1.16) · {len(data):,} bytes")
    print(f"{TESTED}  {path}")


if __name__ == "__main__":
    main()
