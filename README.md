# CDJ-350 Club Controls

A firmware patch for using Pioneer CDJ-350s with rekordbox in **PC CONTROL**.
Start a loop with one tap, resize it with the same buttons, and step through
memory cues. Everything travels over the existing USB cable. No background
MIDI bridge is needed.

| Button | Outside a loop | Inside a loop |
| --- | --- | --- |
| BEAT LOOP − | Start 4 beats | Halve |
| BEAT LOOP + | Start 8 beats | Double |
| RELOOP/EXIT | Recall loop | Exit loop |

**PLAYLIST** calls the previous memory cue. **BPM LOCK** calls the next.
In 4/4, tap **+** twice for a four-bar loop. SEARCH, TRACK SEARCH and the
browse knob keep their usual functions. There is no extra load protection.

> [!WARNING]
> **Experimental, unofficial firmware.** Flashing can leave the player unusable.
> Rollback to stock has passed in QEMU only. Keep the original update and
> read the [setup guide](docs/setup.md) before flashing.

## Which version?

**Club Controls v0.1.0** is built from **Pioneer 1.14**. The **1.16**
shown in Utility is our custom update label. Other mods can use the same
number. Use the file hash below to identify this exact build.

## Build locally

Use Python 3.12 with no extra packages. Download [AlphaTheta’s CDJ-350 1.14 ZIP](https://downloads.support.alphatheta.com/firmwares/dj-players/CDJ-350/CDJ-350v114.zip)
and extract it outside the repository. To build from a fresh checkout, run

```sh
git clone https://github.com/ryan-voitiskis/cdj-350-club-controls.git
cd cdj-350-club-controls
python3.12 build.py /path/to/original/C350MAIN.UPD
```

The patcher checks the original file, rebuilds MAIN in memory and writes
`build/C350MAIN.UPD` only if it matches the tested build. It refuses to
overwrite an existing file. No firmware is distributed here.

| File | SHA-256 |
| --- | --- |
| Pioneer 1.14 input | `f3ded5970b11037a50041144a8d36bdb7f54534d001da63bdded05b71679c565` |
| Club Controls v0.1.0 output | `b53349894edd1aa0785929b30e54cd1cc686f0d9221d99e86cb749a39b35c08e` |

## Connect to rekordbox

Follow the [installation and MIDI setup guide](docs/setup.md).
The firmware adds a second USB MIDI port called **Club Controls**.
Import the matching [profile](mappings/) there and leave **Port 1** empty.
Match each player’s MIDI channel to its deck number. The loop buttons
wait for rekordbox to report whether a loop is active.

Tested on two CDJ-350s with rekordbox 7.3.0 on Apple Silicon, a DDJ-XP2
connected for MIDI Learn on the Free plan, and a Xone:96 handling audio.
The patch provides no hardware unlock. Windows, USB audio and standalone
playback are untested. A player sometimes needs to re-enter PC CONTROL
after restarting rekordbox.

## Development

See [how it works and how to test it](docs/firmware.md) and the
[roadmap](ROADMAP.md). Please keep firmware images and dumps out of issues
and pull requests.

Thanks to FruityLemonade for the [CDJ emulator and firmware research](https://github.com/FruityLemonade/cdj-850-emulator)
used to develop and test this patch. See also [CDJ-350 Mods](https://github.com/FruityLemonade/cdj-350-mods)
for standalone playback features. The two patch sets have not been tested together.

The patcher, tools, tests, documentation and mappings are licensed under
[GPL-2.0-only](LICENSE). This project is independent of Pioneer DJ and AlphaTheta.
