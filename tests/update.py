# SPDX-License-Identifier: GPL-2.0-only
"""Simulate a USB install and rollback in QEMU. No physical media are used."""

import argparse
import re
import subprocess
import tempfile
import time
from hashlib import sha256
from pathlib import Path
from struct import pack_into

STOCK = "f3ded5970b11037a50041144a8d36bdb7f54534d001da63bdded05b71679c565"
SETTINGS = 0x3F0000
FLASH_SIZE = 0x400000


def deck_two(base):
    """Seed an emulated stock flash with MIDI channel 2 and an active sector marker."""
    flash = bytearray(base.ljust(FLASH_SIZE, b"\xff"))
    flash[0x3F8000:0x3F8018] = bytes.fromhex("c3021100") + bytes(20)
    flash[-4:] = b"ACTV"
    return bytes(flash)


def fat32(path, payload):
    """Sparse MBR disk with one 64 MiB FAT32 volume, one sector per cluster."""
    sec, lba, num, reserve, fatsize = 512, 2048, 131072, 32, 1024
    mbr, boot, fsi, root = (bytearray(sec) for _ in range(4))
    pack_into("<B3sB3sII", mbr, 446, 0x80, b"\x20\x21\x00", 0x0C, b"\xfe\xff\xff", lba, num)
    pack_into(
        "<3s8sHBHBHHBHHHII",
        boot,
        0,
        b"\xeb\x58\x90",
        b"MSDOS5.0",
        sec,
        1,
        reserve,
        2,
        0,
        0,
        0xF8,
        0,
        63,
        255,
        lba,
        num,
    )
    pack_into("<IHHIHH", boot, 36, fatsize, 0, 0, 2, 1, 6)
    pack_into("<BBBI11s8s", boot, 64, 0x80, 0, 0x29, 0x350116, b"CDJ350     ", b"FAT32   ")
    count = (len(payload) + sec - 1) // sec
    pack_into("<I", fsi, 0, 0x41615252)
    pack_into("<III", fsi, 484, 0x61417272, num - reserve - fatsize * 2 - 1 - count, 3 + count)
    for block in (mbr, boot, fsi):
        block[510:] = b"\x55\xaa"
    fat = bytearray(sec * fatsize)
    pack_into("<III", fat, 0, 0x0FFFFFF8, 0xFFFFFFFF, 0x0FFFFFFF)
    for i in range(3, count + 3):
        pack_into("<I", fat, i * 4, i + 1 if i < count + 2 else 0x0FFFFFFF)
    pack_into("<11sB", root, 0, b"CDJ350     ", 8)
    pack_into("<11sB10sHHHI", root, 32, b"C350MAINUPD", 32, bytes(10), 0, 0x5C93, 3, len(payload))
    with path.open("xb") as img:
        img.truncate((lba + num) * sec)
        img.write(mbr)
        for offset in (0, 6):
            img.seek((lba + offset) * sec)
            img.write(boot + fsi)
        img.seek((lba + reserve) * sec)
        img.write(fat + fat + root + payload)


def boot(binary, work, log, *, version=None):
    updating = version is None
    expected = "COMPLETE" if updating else f"Main {version}"
    keys = "0:+usb,0:+reloop,3500:-reloop,3500:-usb" if updating else "0:+reloop,12000:-reloop"
    env = {
        "HOME": str(work),
        "TMPDIR": str(work),
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "CDJ850_PANEL_SCRIPT": keys,
        "CDJ_USB_ATTACH_MS": "5000",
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
        "if=pflash,file=flash.bin,format=raw,snapshot=off",
    ]
    if updating:
        cmd.extend(
            [
                "-drive",
                "if=none,id=usbstk,file=update.img,format=raw,snapshot=on",
                "-device",
                "usb-storage,drive=usbstk,port=1",
            ]
        )
    deadline = time.monotonic() + (240 if updating else 60)
    with log.open("xb") as f:
        proc = subprocess.Popen(
            cmd, cwd=work, env=env, stdout=f, stderr=f, stdin=subprocess.DEVNULL
        )
        try:
            while time.monotonic() < deadline:
                text = log.read_text(errors="replace")
                panel = [
                    line.split("panel: text ")[1]
                    for line in text.splitlines()
                    if "panel: text " in line
                ]
                if proc.poll() is not None or re.search(r"E-\d{4}", text):
                    raise RuntimeError(text[-1200:])
                if any(expected in row for row in panel):
                    if updating:
                        assert any("DOWNLOAD" in row for row in panel[:-1]), panel
                    print(log.name, expected, flush=True)
                    return panel
                time.sleep(0.2)
            raise TimeoutError(text[-1200:])
        finally:
            proc.terminate()
            try:
                proc.wait(6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def install(binary, work, version, target):
    flash = work / "flash.bin"
    before = flash.read_bytes()
    assert before[0x60010:0x60014] != version.encode()
    stick = work / "update.img"
    fat32(stick, target)
    boot(binary, work, work / f"{version}.log")
    stick.unlink()
    # Compare all four MiB. This also checks recovery, erased padding,
    # the saved channel and settings sectors beyond the updater's range.
    expected = target.ljust(SETTINGS, b"\xff") + before[SETTINGS:]
    assert flash.read_bytes() == expected, "Unexpected flash content after update"
    boot(binary, work, work / f"{version}-boot.log", version=version)
    assert flash.read_bytes() == expected, "Flash changed during reboot"


def main():
    if not __debug__:
        raise SystemExit("Run without -O to enable checks")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("qemu", type=Path)
    parser.add_argument("stock", type=Path)
    parser.add_argument("update", type=Path)
    args = parser.parse_args()
    binary = args.qemu.resolve(strict=True)
    stock = args.stock.read_bytes()
    if sha256(stock).hexdigest() != STOCK:
        parser.error("Expected the original CDJ-350 1.14 firmware")
    update = args.update.read_bytes()
    assert update[:0x60010] == stock[:0x60010]
    assert update[0x60010:0x60020] == b"1.16" + stock[0x60014:0x60020]
    end = 0x60024 + int.from_bytes(update[0x60020:0x60024])
    assert 0x60024 < end < end + 2 <= len(update) <= SETTINGS
    assert sum(update[0x60020:end]) & 0xFFFF == int.from_bytes(update[end : end + 2])

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        initial = deck_two(stock)
        flash = work / "flash.bin"
        flash.write_bytes(initial)
        install(binary, work, "1.16", update)
        install(binary, work, "1.14", stock)
        assert flash.read_bytes() == initial
    print("PASS QEMU USB update, reboot, rollback and reboot. Restored all 4 MiB.")


if __name__ == "__main__":
    main()
