# Roadmap

## Next up · reliable startup

Two players passed a simultaneous power cycle with rekordbox already open.
Starting rekordbox with both players connected required deck selection again.
On one cold start the left player stayed at `Deck 1?` despite a recorded knob
press. Re-entering PC CONTROL and selecting 1 restored the title. The cause
is still open.

1. Compare both startup orders on stable players with distinct tracks already
   loaded. Record physical port, MIDI channel, deck choice and displayed title.
2. Check the first loop press without priming a loop in software. Distinguish
   a missing HID assignment from missing MIDI loop feedback. Verify native
   EXIT on each side while the other loop stays active.
3. Repeat the full button test after replacing the faulty + switch on one
   test player. Verify rollback on physical hardware before recommending it.

## Later experiments

- Show the project name and stock base in Utility so the numeric update
  label cannot be mistaken for an official release.
- Try opt-in PC CONTROL on startup while keeping normal source selection.
- Explore an optional DISC EJECT mapping for saving a memory cue. Check the
  native unload action first. Keep TRACK SEARCH unchanged.

Use [the emulator tests](docs/firmware.md#tests) before trying a new build
on a player. Keep the v0.1.0 image reproducible as the reference.
