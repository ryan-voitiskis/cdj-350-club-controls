# SPDX-License-Identifier: GPL-2.0-only
"""Exercise PC CONTROL in FruityLemonade's CDJ-350 QEMU machine over loopback."""

import argparse
import socket
import struct
import subprocess
import tempfile
import time
from pathlib import Path

# Panel key, expected MIDI note, host loop status to send during the press.
# Unknown loop state must suppress both edges of the first two taps.
STEPS = (
    ("loop_divide_minus", None, None),
    ("loop_divide_plus", None, None),
    ("playlist", 0x2E, False),
    ("loop_divide_minus", 0x40, True),  # start 4
    ("loop_divide_plus", 0x43, None),  # double
    ("loop_divide_minus", 0x42, None),  # halve
    ("reloop", 0x08, False),  # native EXIT
    ("loop_divide_plus", 0x41, True),  # start 8
    ("bpm_lock", 0x26, None),
)


def feedback(channel, active):
    # Include conflicting states for the other deck and the original cable.
    value = 127 if active else 0
    return bytes(
        [
            0x04,  # MIDI OUT endpoint
            0x19,
            0x9F,
            3 + channel,
            value,
            0x19,
            0x9F,
            6 - channel,
            127 - value,
            0x09,
            0x9F,
            3 + channel,
            127 - value,
        ]
    )


def check(sock, process, channel):
    note_on = 0x90 | (channel - 1)
    expected = [
        ((0x09 if key == "reloop" else 0x19, note_on, note, velocity), state)
        for key, note, state in STEPS
        if note is not None
        for velocity in (127, 0)
    ]
    port_name = None
    exit_edges = []
    deadline = time.monotonic() + 60
    while process.poll() is None and time.monotonic() < deadline:
        try:
            data, peer = sock.recvfrom(8192)
        except TimeoutError:
            continue
        endpoint = data[0]
        if endpoint == 0 and data[1:].startswith(b"configured "):
            # Ask for the name of the second cable (USB string descriptor 5).
            sock.sendto(struct.pack("<BBBHHH", 0x80, 0x80, 6, 0x0305, 0x409, 255), peer)
            continue
        # Endpoint packets carry eight bytes of virtual time after the address.
        payload = data[9:]
        if endpoint == 0x80:
            port_name = payload[3:].decode("utf-16le")  # status, length, type, text
        elif endpoint == 0x87:
            if len(payload) != 20 or payload[1] & 0x0C:
                raise AssertionError(f"Unexpected HID loop report {payload.hex()}")
            pressed = bool(payload[1] & 0x20)
            if pressed != (exit_edges[-1] if exit_edges else False):
                exit_edges.append(pressed)
        elif endpoint == 0x83:
            for event in struct.iter_unpack("4B", payload):
                if event[0] == 0x0B:  # stock tempo slider CCs at boot
                    continue
                want, state = expected.pop(0) if expected else (None, None)
                if event != want:
                    raise AssertionError(f"Unexpected MIDI {event}, expected {want}")
                if event[3] and state is not None:
                    sock.sendto(feedback(channel, state), peer)
            if not expected:
                if port_name != "Club Controls" or exit_edges != [True, False]:
                    raise AssertionError(f"{port_name=}, HID EXIT {exit_edges=}")
                return
    result = "timed out" if process.returncode is None else f"exited with {process.returncode}"
    raise RuntimeError(f"QEMU {result} with {len(expected)} MIDI events missing")


def run(binary, update, channel):
    # Set the Utility MIDI channel in a temporary 4 MiB flash image.
    flash = bytearray(update.ljust(0x400000, b"\xff"))
    flash[0x3F8000:0x3F8018] = bytes([0xC3, 2, 0x10 | (channel - 1)]) + bytes(21)
    flash[0x3FFFFC:] = b"ACTV"
    taps = [f"{9000 + i * 650}:{key}:300" for i, (key, _, _) in enumerate(STEPS)]
    with (
        tempfile.TemporaryDirectory() as tmp,
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock,
    ):
        (Path(tmp) / "flash.bin").write_bytes(flash)
        sock.bind(("127.0.0.1", 0))
        sock.settimeout(0.25)
        env = {
            "HOME": tmp,
            "TMPDIR": tmp,
            "CDJ_USBF_HOST": str(sock.getsockname()[1]),
            "CDJ850_PANEL_SCRIPT": "4000:pc:1500," + ",".join(taps),
        }
        cmd = [
            binary,
            "-M",
            "cdj350",
            "-display",
            "none",
            "-monitor",
            "none",
            "-serial",
            "none",
            "-audio",
            "none",
            "-nic",
            "none",
            "-icount",
            "shift=2,align=off,sleep=off",
            "-drive",
            "if=pflash,file=flash.bin,format=raw,snapshot=on",
        ]
        with (
            tempfile.TemporaryFile() as log,
            subprocess.Popen(
                cmd, cwd=tmp, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log
            ) as process,
        ):
            try:
                check(sock, process, channel)
            except Exception:
                log.seek(0)
                print(log.read()[-1000:].decode(errors="replace"))
                raise
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(4)
                    except subprocess.TimeoutExpired:
                        process.kill()
    print(
        f"PASS channel {channel} - feedback gating, cues, 4/double/halve/EXIT/8, releases",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("qemu", type=Path, help="CDJ build of qemu-system-sh4eb")
    parser.add_argument("update", type=Path, help="built C350MAIN.UPD")
    args = parser.parse_args()
    update = args.update.read_bytes()
    if len(update) > 0x3F0000 or update[0x60000:0x6000C] != b"CDJ-350 MAIN":
        parser.error("expected a CDJ-350 firmware update")
    for channel in (1, 2):
        run(args.qemu.resolve(strict=True), update, channel)


if __name__ == "__main__":
    main()
