# PC CONTROL internals

All addresses refer to Pioneer CDJ-350 MAIN 1.14 on the big-endian SH-2A.
Subtract `0x0C000000` for an offset in decompressed MAIN. These offsets
do not index the UPD file directly.

## From panel to USB

| Address | Function |
| --- | --- |
| `0x0C0C6804` | Assemble the panel’s two frames into ten 16-bit words |
| `0x0C0F7AD8` | Dispatch the panel state in PC CONTROL |
| `0x0C0F6B40` | Build the 20-byte HID input report at `0x0CDC04B0` |
| `0x0C0F6FF8` | Initialise MIDI slots |
| `0x0C0F741A` | Copy the HID report, detect changes and queue MIDI events |
| `0x0C0F68F2` | Handle 36-byte HID reports from the host, including status and text |

The stock MIDI builder reads a copy of the HID report. Simply clearing
the two HID bits would silence MIDI too. [The patch](../controls.py) reads
the panel bits directly for the two loop buttons. It leaves the native
RELOOP/EXIT path intact.

| Button | Panel word and mask | Stock HID byte and mask | MIDI slot | Club Controls note |
| --- | --- | --- | ---: | --- |
| − | W7 `4000` | 1 · `04` | 19 | `40` start 4, `42` halve |
| + | W7 `8000` | 1 · `08` | 18 | `41` start 8, `43` double |
| PLAYLIST | W9 `0400` | 6 · `40` | 23 | `2E` previous cue |
| BPM LOCK | W7 `0001` | 6 · `20` | 21 | `26` next cue |

Notes and masks are hex. Byte and slot indices start at zero. A press
uses velocity 127. Release uses velocity 0 and the same note, even when
the loop state changes while the button is down.

## Feedback

USB MIDI cable 0 keeps the original controls. Cable 1 carries the four
buttons above to the host on endpoint `83` and accepts feedback on `04`.
The stock USB device identity and HID interface remain in place.

The `GetLoopActive` mapping sends `9F 04` for Deck 1 or `9F 05` for Deck 2,
followed by `00` for idle or `7F` for looping. Until the first valid status,
± stay silent. After a start, the player suppresses a repeat start for 20
MIDI polls. Active feedback immediately permits a resize.

**Trade-off.** The new handlers occupy parts of `0x0C017782–0x0C017BCF`.
Five internal diagnostics (`sem`, `flg`, `dtq`, `mtx`, `mbx`) now return an
error. The two shared literal pools are preserved.

## Build checks

[build.py](../build.py) verifies the full input digest and the byte sums
on the update blocks. The MAIN stream starts at `0x60024`, after a
four-byte length. [lzss.py](../lzss.py) reuses matching tokens and emits
literals where edits invalidate them. The builder checks the stock and
edited round trips, preserves the first `0x60000` bytes, stays below
settings at `0x3F0000` and requires the [known output hash](../README.md#build-locally).

## Tests

From the repository root, run the unit tests without hardware or firmware.

```sh
python3.12 -m unittest discover -s tests
```

For the optional integration tests, build the CDJ-specific
[qemu-system-sh4eb](https://github.com/FruityLemonade/cdj-850-emulator/tree/7cad408816cdd9e27da144aacf739bd5dc8690f3)
and run the patcher first. These tests use temporary flash images, with
no access to physical players or USB sticks.

```sh
QEMU=/path/to/build/qemu-system-sh4eb
python3.12 tests/emulator.py "$QEMU" build/C350MAIN.UPD
python3.12 tests/update.py "$QEMU" /path/to/original/C350MAIN.UPD build/C350MAIN.UPD
```

The panel test covers both channels, missing and conflicting feedback,
presses and releases, cue calls, loop changes and native EXIT.
The USB test boots 1.14, installs the patch, reboots, restores 1.14 and
compares all 4 MiB including settings. Physical rollback remains untested.

On real players the upgrade went through an earlier experimental build
labelled 1.15. Both decks passed separate cue and loop routing checks.
A broken right loop switch on one player limited physical + testing to
the other unit. See [startup observations](../ROADMAP.md) for the remaining issue.
