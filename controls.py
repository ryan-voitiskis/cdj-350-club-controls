# SPDX-License-Identifier: GPL-2.0-only
"""PC CONTROL changes. All offsets are relative to unpacked MAIN at 0x0C000000."""

PORT = "Club Controls"


def configuration(original):
    # Replace only the MIDIStreaming interface. Keep device, audio and HID.
    assert original[0x79:0x82] == bytes.fromhex("090403000101030005")
    assert original[0xA1:0xA6] == bytes.fromhex("0525010101")
    # Interface uses the existing CDJ MIDI name (#4). Reserve #5 for cable 1.
    midi = bytes.fromhex("""
        090403000201030004 07240100016100
        092403010101020100 062402020200
        062402020405 092403010301040105
        062402010500 062402010705
        092403020601050100 092403020801070105
        090583024000000000 062501020103
        090504024000000000 062501020507
    """)
    # Device -> host via 83, jacks 1/3. Host -> device via 04, jacks 5/7.
    assert len(midi) - 9 == int.from_bytes(midi[14:16], "little")
    conf = original[:0x79] + midi + original[0xA6:]
    conf[2:4] = len(conf).to_bytes(2, "little")
    assert len(conf) == 259 and conf[-32:-23].hex() == "090404000203000006"
    return bytes(conf)


def patch(original: bytes) -> bytes:
    """Apply the loop and dual-port MIDI patches to a copy of 1.14."""
    if not __debug__:
        raise ValueError("Run without -O to enable patch checks")
    main = bytearray(original)

    def put(off, old, new):
        assert len(old) == len(new) and main[off : off + len(old)] == old, hex(off)
        main[off : off + len(new)] = new

    def pointer(off, old, new):
        put(off, (0x0C000000 + old).to_bytes(4), (0x0C000000 + new).to_bytes(4))

    # Separate ± from the stock HID report. Read the physical button bits
    # from W7 for MIDI instead, preserving the original multiply in its slot.
    put(
        0xF6C5E,
        bytes.fromhex("36e19007265889033139100185e766032648"),
        bytes.fromhex("a00a 0009 d102 6110 871f a2b1 0009 0cd484a2"),
    )
    put(0xF7064, bytes.fromhex("e216"), bytes.fromhex("e241"))  # +, slot 18
    put(0xF7098, bytes.fromhex("e217"), bytes.fromhex("e240"))  # −, slot 19
    put(0xF71CA, bytes.fromhex("4580 871b"), bytes.fromhex("ad4a 4580"))
    put(0xF71D6, bytes.fromhex("871a"), bytes.fromhex("871e"))

    # Replace five internal debug handlers. Preserve the two literal pools
    # used by adjacent code. Point each displaced command at return -1.
    def place(off, data):
        if isinstance(data, str):
            data = bytes.fromhex(data)
        end = off + len(data)
        assert any(
            a <= off < end <= b
            for a, b in [(0x17782, 0x17844), (0x178C8, 0x17AF0), (0x17B50, 0x17BD0)]
        )
        put(off, original[off:end], data)

    place(0x17782, "e0ff 006b")
    for i, target in enumerate((0x17782, 0x17826, 0x17948, 0x17AAE, 0x17A12)):
        pointer(0x139A04 + 16 * i, target, 0x17782)

    conf = configuration(main[0x1CAAFC:0x1CABC2])
    place(0x178C8, conf)
    for off in (0xC4E90, 0x1CAC18):
        pointer(off, 0x1CAAFC, 0x178C8)
    title = PORT.encode("utf-16le")
    put(
        0x1CACD8,
        bytes([40, 3]) + "USB MIDI Interface2".encode("utf-16le"),
        (bytes([len(title) + 2, 3]) + title).ljust(40, b"\0"),
    )

    # Insert bulk OUT pipe 4 (64 bytes, buffer 12) between MIDI IN and HID.
    pipes = main[0x1CAEB4:0x1CAEDC]
    pipes[20:20] = bytes.fromhex("0004 4004 000c 0040 0000")
    place(0x179D0, pipes)
    pointer(0x1CAEDC, 0x1CAEB4, 0x179D0)

    place(0x17A10, bytes(64))  # receive buffer
    place(0x17A50, b"\xff" * 16 + bytes(4))  # 16 channel states and guard counter

    # Both MIDI init calls use this literal. Clear state for channel 1/2 and
    # the pending counter on each entry. All other channels remain unknown.
    pointer(0xF7E60, 0xF74D6, 0x17788)
    place(
        0x17788,
        """
        d103 e0ff 2102 e000 1104 d102 412b 0009 0c017a50 0c0f74d6
    """,
    )

    # On each MIDI poll, tick the repeat guard, clearing it as soon as the
    # local channel reports an active loop. Arm pipe 4 only if the
    # USB function is configured and the pipe idle/complete. Tail-call
    # the actual channel getter. r4 = pipe, r5 = length, r6 = receive buffer.
    pointer(0xF755C, 0x85512, 0x177A0)
    place(
        0x177A0,
        """
        d115 6012 2008 8909 70ff d214 6220 321c 72f0 6220 4215 8b00 e000 2102
        06c01c40 6061 c970 8830 8b0b
        d107 6011 c8fd 8b07 4f22 d606 e404 d106 410b e540 4f26 0009
        d104 412b 0009 0009 0c1d51ca 0c017a10 0c002ab8 0c085512
        0c017a60 0cdc0740
    """,
    )

    # Completion handler. Forward every other pipe to the existing callback.
    # r1 = received bytes / 4 (1..16), r2 = cursor, r3 = two state bytes.
    # Only exact cable 1 GetLoopActive messages set the note offset (2 or 0).
    pointer(0x2E54, 0xF7A40, 0x17B50)
    place(
        0x17B50,
        """
        6043 8804 8902 d112 412b 0009
        d111 6112 4109 2118 891b e010 3106 8918
        d20e d30f 6026
        d50f 3050 8b01 e002 8030
        d50d 3050 8b01 e000 8030
        d50c 3050 8b01 e002 8031
        d50a 3050 8b01 e000 8031
        4110 8be8 006b
        0c0f7a40 0c1d51e4 0c017a10 0c017a50
        199f047f 199f0400 199f057f 199f0500
    """,
    )

    # Note builder. r12 is the slot, r13 its storage, r6 the MIDI status.
    # On a nonzero velocity for slot 18 (+) or 19 (-), choose 41 or 40 hex
    # and add the channel's state offset. Release reuses that slot's note.
    put(
        0xF7492,
        bytes.fromhex("35d14001 0464 6413 7402 666c 32d14002 0454"),
        bytes.fromhex("d503 452b 0464 0009 0009 0009 0009 0c017a68"),
    )
    # 0xFF means no status yet. Suppress both edges while unknown, or
    # if another idle start arrives within 20 MIDI polls of a start.
    # Active feedback permits resizing immediately. Skipping an edge backs
    # out the queue counters r7/r14. Its slot will be overwritten next time.
    place(
        0x17A68,
        """
        666c 32d14002 6403 60c3 8812 8901 8813 8b17 2228 8912
        6063 c90f d513 025c 4211 8b1a
        2228 8b04 5054 2008 8b15 e014 1504
        60c3 702e ca01 302c 80d1 0009 84d1 88ff 890c
        32d14002 35d14001 6043 6413 7402 0454 d406 442b 0009
        e0ff 80d1 77ff 7efc d403 442b 0009 0009
        0c017a50 0c0f74a4 0c0f74b0
    """,
    )
    # Store velocity and cable/CIN. Only slots 18,19,21,23 move to cable 1.
    put(
        0xF74A4,
        bytes.fromhex("6513 7503 0524 e2fc 462c 0164"),
        bytes.fromhex("d501 452b 0009 0009 0c017800"),
    )
    place(
        0x17800,
        """
        6513 7503 0524 6403 60c3 8812 8909 8813 8907 8815 8905 8817 8903
        e2fc 462c a001 0009 e619 6043 d202 422b 0164 0009 0009 0c0f74b0
    """,
    )

    assert main[0x85512:0x8551A] == bytes.fromhex("d66f 6060 000b c90f")
    assert main[0x1A687C:0x1A787C] == original[0x1A687C:0x1A787C]
    assert main[0x1CAAE0:0x1CAAFC] == original[0x1CAAE0:0x1CAAFC]
    assert main[0x1CC678:] == original[0x1CC678:]
    return bytes(main)
