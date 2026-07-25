# Microphone Mute and Repository Migration Design

## Goal

Relocate the currently running X-Touch MINI volume-controller repository from
`/home/kallum/Midi-controller` to `/home/kallum/code/midi`, preserve its Git
history and local changes, and make the top-row button in column 1 toggle the
default microphone's mute state.

## Current State

- GNOME launches the controller from
  `/home/kallum/.config/autostart/xtouch.desktop`.
- The running command is
  `/home/kallum/midivenv/bin/python /home/kallum/Midi-controller/x-touch.py`.
- `/home/kallum/Midi-controller` is a standalone Git checkout whose `origin`
  is `git@github.com:kallum-cooper/x-touch-midi.git`.
- At discovery, the checkout was at commit `a258a0f` on `main`, before this
  design document was committed.
- The working tree maps knob 2 to Vivaldi as a local modification and contains
  an untracked `midi_debug.py`.
- The obsolete, disabled `xtouch.service` points to a different script and
  does not launch the running process.

## Repository Migration

Copy the complete standalone repository into `/home/kallum/code/midi`,
including `.git`, all tracked files, the local Vivaldi modification, and
`midi_debug.py`.

Before changing startup, compare the old and new repositories:

- current commit and branch;
- configured Git remotes;
- Git working-tree status;
- file contents, including hidden files, while excluding generated runtime
  caches if any exist.

Update `/home/kallum/.config/autostart/xtouch.desktop` to run
`/home/kallum/code/midi/x-touch.py`. Stop the old process and start the
controller using the updated autostart command. Confirm that the running
process references the new path and that existing volume controls still work.

Keep `/home/kallum/Midi-controller` until the repository comparison and
runtime verification both pass. Delete it only after those checks succeed. If
any check fails, retain the original directory and restore its autostart path.

## Microphone Button Behaviour

Extend the MIDI polling loop to process Note On messages as well as the
existing Control Change messages.

The live MIDI diagnostic showed that this controller's top-row button in
column 1 is configured as Note 8 on MIDI channel 11. A Note 8 message with
nonzero velocity therefore represents a press of that button. On that event,
run:

```text
pactl set-source-mute @DEFAULT_SOURCE@ toggle
```

Ignore the matching Note Off release so releasing the button does not toggle
the microphone a second time. Ignore other button notes.

After toggling, query the default source's mute state and display either
`Microphone: Muted` or `Microphone: Unmuted` through the existing on-screen
display. Preserve all current knob behaviour and mappings, including the local
Vivaldi mapping.

MIDI button-light control is outside this change. It would require opening an
output port and synchronising controller LED state with microphone changes
made outside this program.

## Components and Data Flow

Keep the existing single-process Tk polling architecture, with three focused
responsibilities:

1. The MIDI polling loop classifies incoming messages and dispatches knob
   changes or button presses.
2. A microphone helper toggles and queries the default source through
   `pactl`.
3. The OSD renders volume percentages or microphone status without owning
   audio-control logic.

For a button press, data flows from the MIDI input, through the Note On
dispatcher, to the microphone helper, and finally to the OSD with the
resulting state.

## Error Handling

Run `pactl` without invoking a shell and inspect its return status. A missing
default source or other `pactl` failure must not terminate the MIDI loop.
Instead, show `Microphone: Error` and allow later controller events to
continue.

Repository comparison or runtime-verification failures must stop the
migration before deletion of the original checkout.

## Testing and Verification

Add automated tests with mocked MIDI events, subprocess results, and OSD
calls. Verify that:

- the captured channel-11 Note 8 press toggles the microphone exactly once;
- the captured channel-11 Note 8 release does nothing;
- other button notes do nothing;
- muted, unmuted, and error results produce the correct OSD status;
- existing knob dispatch remains unchanged.

Run syntax checks and automated tests before modifying autostart.

Runtime verification must then confirm:

- the new process uses `/home/kallum/code/midi/x-touch.py`;
- an existing volume knob still controls its mapped application;
- pressing top-row button 1 changes the reported mute state of
  `@DEFAULT_SOURCE@`.

Only after all repository and runtime checks pass may the original checkout
be removed.
