# Install and connect

Test one player at a time, away from a set. Keep the original Pioneer file
on a separate, labelled stick. The stock and patched files have the same
name. A failed update can prevent the player from entering update mode again.

## USB update

1. [Build the update](../README.md#build-locally). Copy only the generated
   `build/C350MAIN.UPD` to the root of a FAT or FAT32 stick with at least
   4 MB free. Verify the copy, replacing the volume name as needed.

   ```sh
   python3.12 build.py --verify /Volumes/MYUSB/C350MAIN.UPD
   ```

2. Eject the stick from the computer. Follow [Pioneer’s CDJ-350 update guide, pp. 3–4](https://downloads.support.alphatheta.com/firmwares/dj-players/CDJ-350/CDJ-350_update_guide_en.pdf#page=3).
   Eject any disc, switch the player off and disconnect both USB ports.
3. Hold the square **USB source** button below the display and **RELOOP/EXIT**
   beside OUT. Power on and keep holding until **DOWNLOAD**. Release the
   buttons and insert the stick in the top port.
4. **Keep power and the stick connected until COMPLETE.** If the update
   stalls or reports an error, follow the troubleshooting section of the
   manufacturer’s guide. After completion, switch off, remove the stick
   and restart. Hold DISPLAY for one second to open Utility. Check
   **VERSION No.** for `1.16`.

The update procedure comes from Pioneer. The patched image is unofficial.
Returning to the original 1.14 via USB has been tested only in emulation.

## Set up the MIDI ports on macOS

Set **MIDI CH.** in Utility, then connect the rear USB cable and hold the
computer source button to enter PC CONTROL. Keep each player on its own
USB port. Both players share a USB identity, so connect one at a time
during initial setup.

| Player | MIDI CH. | Mac MIDI device name | rekordbox profile |
| --- | --- | --- | --- |
| Left | 1 | Deck 1 | [Deck 1 Club Controls](../mappings/Deck%201%20Club%20Controls.midi.csv) |
| Right | 2 | Deck 2 | [Deck 2 Club Controls](../mappings/Deck%202%20Club%20Controls.midi.csv) |

On our Mac, rekordbox hid both ports under the default Pioneer device
name. Renaming the CoreMIDI device made them appear. The optional
[Swift helper](../tools/midi.swift) uses the local MIDI device ID and
changes the name seen by **all MIDI apps on this Mac**. It leaves the
player’s USB identity and HID interface alone.

1. Quit rekordbox. With Swift installed, run `swift tools/midi.swift`.
   With no arguments it only lists connected CDJ-350s. Expect **Port 1**
   and **Club Controls**, each with one input and one output.
2. Identify the player by connecting it on its own. Record the current
   name. Replace `ID` with the printed number, including a leading minus
   sign if present. Run `swift tools/midi.swift ID "Deck 1"` for the left
   player. The helper prints the undo command.
3. Leave that player connected, attach the second player and run the list
   command again. Use the new ID with `swift tools/midi.swift ID "Deck 2"`.
   Check both names before continuing.

**Only one input and no output?** macOS can reuse the old MIDI layout.
In [Audio MIDI Setup → Window → Show MIDI Studio](https://support.apple.com/en-au/guide/audio-midi-setup/ams1001/mac),
back up the MIDI configuration first. Disconnect the affected player.
If you can identify its stale offline entry, remove only that entry,
reconnect the player on the same port and rescan. Its MIDI IDs can change.
Check the port list again before considering a reflash.

## Map and test

1. Start rekordbox in **Performance** mode with MIDI Learn available.
   For each player choose the matching deck number and press the knob once.
   Wait for assignment before pressing again. Once connected, a
   [knob press loads the highlighted track](https://cdn.rekordbox.com/files/20250907160902/CDJ_XDJ_Control_Mapping_en_CDJ-3000X.pdf#page=23).
2. Open **MIDI → Connected device**. Select **Deck 1 Club Controls**.
   [Export existing settings before importing](https://cdn.rekordbox.com/files/20241203210623/rekordbox7.0.5_midi_learn_operation_guide_EN.pdf#page=6)
   the matching CSV. Repeat for Deck 2. Leave both **Port 1** mappings
   empty. Both profiles include both channels and a loop feedback row.
3. With playback paused and no stick inserted, hold USB source until
   **NO USB** and re-enter PC CONTROL with rekordbox open. Re-select the
   number on each player. This also helped when loop buttons were silent
   on first import or a player stayed on the deck prompt.
4. **Lower both mixer channels.** A loop press can start playback from
   pause. Load different tracks and match the titles on both displays.
   Outside a loop, tap left − and right +. Look for orange **4** and **8**
   in rekordbox. Repeat for **2** and **16**. Exit the left loop first.
   The right loop should stay active until you exit it separately.
5. On a paused track with two memory cues, start between them. Check
   PLAYLIST moves back and BPM LOCK moves forward.

If the titles are correct but the loops affect the wrong deck, check **MIDI CH.**
on the player. The deck selector assigns HID and leaves the MIDI channel alone.
