# SPDX-License-Identifier: GPL-2.0-only
"""CDJ-350 MAIN compression. Flag bits run from low to high."""

RING, START = 4096, 4078


def decode(data: bytes) -> bytes:
    ring = bytearray(b" " * RING)
    pos = START
    out = bytearray()
    i, end = 0, len(data)
    while i < end:
        flags = data[i]
        i += 1
        for bit in range(8):
            if i >= end:
                break
            if flags >> bit & 1:
                b = data[i]
                i += 1
                out.append(b)
                ring[pos] = b
                pos = (pos + 1) % RING
            else:
                if i + 1 >= end:
                    raise ValueError("Truncated LZSS match")
                lo, hi = data[i], data[i + 1]
                i += 2
                off = lo | (hi & 0xF0) << 4
                for k in range((hi & 0x0F) + 3):
                    b = ring[(off + k) % RING]
                    out.append(b)
                    ring[pos] = b
                    pos = (pos + 1) % RING
    return bytes(out)


def encode(stream: bytes, image: bytes) -> bytes:
    """Reuse the original token boundaries, expanding invalid matches to literals.

    The patch must preserve length and the first ring of uncompressed data.
    """
    output = bytearray()
    flag = 0
    pos = 0

    def token(data):
        nonlocal flag, flag_index
        if flag == 0:
            flag_index = len(output)
            output.append(0)
        if len(data) == 1:
            output[flag_index] |= 1 << flag
        output.extend(data)
        flag = (flag + 1) % 8

    flag_index = 0
    cursor = 0
    while cursor < len(stream):
        flags = stream[cursor]
        cursor += 1
        for bit in range(8):
            if cursor == len(stream):
                break
            if flags & (1 << bit):
                token(image[pos : pos + 1])
                cursor += 1
                pos += 1
                continue
            match = stream[cursor : cursor + 2]
            lo, hi = match
            cursor += 2
            size = (hi & 15) + 3
            offset = lo | ((hi & 0xF0) << 4)
            # A read at the current write cursor refers to the previous wrap.
            distance = (START + pos - offset - 1) % RING + 1
            target = image[pos : pos + size]
            # Comparing to image handles overlapping matches. The first ring
            # is untouched and can include references to the initial spaces.
            if pos < distance or image[pos - distance : pos - distance + size] == target:
                token(match)
            else:
                for byte in target:
                    token(bytes([byte]))
            pos += size
    if pos != len(image):
        raise ValueError("MAIN length changed")
    return bytes(output)
