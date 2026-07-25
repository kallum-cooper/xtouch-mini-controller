#!/usr/bin/env python3
import rtmidi

midi_in = rtmidi.MidiIn()
ports = midi_in.get_ports()
print("Available MIDI ports:", ports)

# change this to your device
DEVICE_NAME = "X-TOUCH MINI MIDI 1"

port_index = None
for i, name in enumerate(ports):
    if DEVICE_NAME in name:
        port_index = i
        break

if port_index is None:
    print(f"{DEVICE_NAME} not found")
    exit(1)

midi_in.open_port(port_index)
print(f"Listening to {DEVICE_NAME}... Press a button now!")

try:
    while True:
        msg = midi_in.get_message()
        if msg:
            message, delta = msg
            print(message)
except KeyboardInterrupt:
    print("Exiting...")
finally:
    midi_in.close_port()
