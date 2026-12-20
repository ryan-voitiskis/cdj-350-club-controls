// SPDX-License-Identifier: GPL-2.0-only
// List CDJ-350s by default. Change only a selected device's local CoreMIDI name.
import CoreMIDI
import Foundation

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data((message + "\n").utf8))
    exit(1)
}

func properties(_ device: MIDIDeviceRef) -> NSDictionary {
    var value: Unmanaged<CFPropertyList>?
    guard MIDIObjectGetProperties(device, &value, true) == noErr,
          let props = value?.takeRetainedValue() as? NSDictionary
    else { fail("Cannot read MIDI properties") }
    return props
}

let args = Array(CommandLine.arguments.dropFirst())
let model = "PIONEER CDJ-350"
let devices = (0..<MIDIGetNumberOfDevices()).map { MIDIGetDevice($0) }
let players = devices.filter {
    let info = properties($0)
    return info["USBVendorProduct"] as? Int == 0x08E40156 && info["model"] as? String == model
        && info["offline"] as? Int == 0
}

if args.isEmpty {
    if players.isEmpty { print("No online CDJ-350. Enter PC CONTROL and try again.") }
    for device in players {
        let info = properties(device)
        print(info["uniqueID"] ?? "?", info["name"] ?? model)
        for port in info["entities"] as? [NSDictionary] ?? [] {
            let inputs = (port["sources"] as? [NSDictionary])?.count ?? 0
            let outputs = (port["destinations"] as? [NSDictionary])?.count ?? 0
            print("  \(port["name"] ?? "?") (\(inputs) in, \(outputs) out)")
        }
    }
    exit(0)
}

guard args.count == 2, let id = Int32(args[0]), ["Deck 1", "Deck 2", model].contains(args[1])
else { fail("Usage: swift tools/midi.swift [ID 'Deck 1'|'Deck 2'|'PIONEER CDJ-350']") }
let matches = players.filter { properties($0)["uniqueID"] as? Int == Int(id) }
guard matches.count == 1, let device = matches.first else { fail("No unique online CDJ-350 with this ID") }
let info = properties(device)
guard let ports = info["entities"] as? [NSDictionary], ports.count == 2,
      ports[1]["name"] as? String == "Club Controls",
      MIDIDeviceGetNumberOfEntities(device) == 2,
      MIDIEntityGetNumberOfSources(MIDIDeviceGetEntity(device, 1)) == 1,
      MIDIEntityGetNumberOfDestinations(MIDIDeviceGetEntity(device, 1)) == 1
else { fail("Expected the bidirectional Club Controls port. Check MIDI Studio.") }
let name = args[1]
if name != model && devices.contains(where: { $0 != device && properties($0)["name"] as? String == name }) {
    fail("That name is in use. Check offline devices too.")
}
if info["name"] as? String == name { print("Already named \(name)"); exit(0) }
guard let old = info["name"] as? String, [model, "Deck 1", "Deck 2"].contains(old)
else { fail("Refusing to replace a custom MIDI name") }
guard MIDIObjectSetStringProperty(device, kMIDIPropertyName, name as CFString) == noErr,
      properties(device)["name"] as? String == name
else { fail("Could not verify the CoreMIDI name. Run without arguments to check.") }
print("\(old) → \(name). To undo, run swift tools/midi.swift \(id) '\(old)'")
