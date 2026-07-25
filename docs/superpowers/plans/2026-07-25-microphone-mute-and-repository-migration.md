# Microphone Mute and Repository Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move the live X-Touch MINI repository to `/home/kallum/code/midi` without losing its history or local changes, then make top-row button 1 toggle the default microphone.

**Architecture:** Preserve the existing single-process Tk/rtmidi design. Add a small `pactl` microphone helper, a status-capable OSD method, and a MIDI-message dispatcher that keeps audio control separate from polling. Copy and verify the repository before editing it, then cut autostart over only after automated checks pass.

**Tech Stack:** Python 3, `python-rtmidi`, Tkinter, PulseAudio/PipeWire compatibility through `pactl`, standard-library `unittest` and `unittest.mock`, Git, GNOME autostart.

## Global Constraints

- The destination is exactly `/home/kallum/code/midi`.
- Preserve the standalone repository's `.git` history and `git@github.com:kallum-cooper/x-touch-midi.git` origin.
- Preserve knob 2's local Vivaldi mapping and the untracked `midi_debug.py`.
- Toggle only `@DEFAULT_SOURCE@`, not every input device.
- This controller's top-row button 1 is configured as Note 8 on MIDI channel 11.
- The captured Note 8 press toggles once; its Note Off release does nothing.
- Keep all existing knob behaviour unchanged.
- Do not add MIDI button-light control.
- Do not remove `/home/kallum/Midi-controller` until copy comparison, automated tests, process-path verification, knob verification, and microphone verification all pass.
- On a migration failure, retain the original checkout and restore its autostart path.

---

## File Structure

- `x-touch.py`: Existing controller, extended with microphone control, status OSD, and message dispatch.
- `tests/test_x_touch.py`: Unit tests that load the hyphenated script with `importlib` and isolate MIDI, audio, and GUI effects with mocks.
- `docs/superpowers/specs/2026-07-25-microphone-mute-and-repository-migration-design.md`: Approved design.
- `docs/superpowers/plans/2026-07-25-microphone-mute-and-repository-migration.md`: This implementation plan.
- `/home/kallum/.config/autostart/xtouch.desktop`: Existing GNOME startup entry; only its script path changes.

### Task 1: Relocate and Prove the Repository Copy

**Files:**
- Copy: `/home/kallum/Midi-controller/**` to `/home/kallum/code/midi/**`
- Verify: `/home/kallum/Midi-controller/.git`
- Verify: `/home/kallum/code/midi/.git`

**Interfaces:**
- Consumes: Existing standalone checkout at `/home/kallum/Midi-controller`.
- Produces: Byte-equivalent standalone checkout at `/home/kallum/code/midi`, still on the same branch, commit, remote, and dirty working-tree state.

- [ ] **Step 1: Record the source repository identity**

Run:

```bash
git -C /home/kallum/Midi-controller rev-parse HEAD
git -C /home/kallum/Midi-controller branch --show-current
git -C /home/kallum/Midi-controller remote -v
git -C /home/kallum/Midi-controller status --short
```

Expected: branch `main`; origin is `git@github.com:kallum-cooper/x-touch-midi.git`; status contains `M x-touch.py` and `?? midi_debug.py`.

- [ ] **Step 2: Confirm the destination contains no material files**

Run:

```bash
find /home/kallum/code/midi -mindepth 1 -not -path '/home/kallum/code/midi/docs' -not -path '/home/kallum/code/midi/docs/superpowers' -not -path '/home/kallum/code/midi/docs/superpowers/plans' -print
```

Expected: no output. Stop without copying if any unrelated file is present.

- [ ] **Step 3: Copy the complete checkout**

Run:

```bash
cp -a /home/kallum/Midi-controller/. /home/kallum/code/midi/
```

Expected: exit code 0 and `/home/kallum/code/midi/.git` exists.

- [ ] **Step 4: Compare source and destination contents**

Run:

```bash
diff -qr --exclude='__pycache__' --exclude='*.pyc' /home/kallum/Midi-controller /home/kallum/code/midi
```

Expected: no output.

- [ ] **Step 5: Compare repository metadata**

Run:

```bash
git -C /home/kallum/code/midi rev-parse HEAD
git -C /home/kallum/code/midi branch --show-current
git -C /home/kallum/code/midi remote -v
git -C /home/kallum/code/midi status --short
```

Expected: every result matches Step 1. Do not change autostart or remove the source if it differs.

- [ ] **Step 6: Record the verified source snapshot**

Run:

```bash
git -C /home/kallum/code/midi tag -a pre-migration-2026-07-25 -m "Verified snapshot before MIDI microphone feature"
```

Expected: `git -C /home/kallum/code/midi rev-parse pre-migration-2026-07-25^{}` equals the source commit recorded in Step 1.

### Task 2: Preserve Existing Local Controller Customizations

**Files:**
- Modify history for: `x-touch.py`
- Add to history: `midi_debug.py`

**Interfaces:**
- Consumes: Verified destination checkout with the Vivaldi diff and untracked MIDI diagnostic script.
- Produces: A clean baseline commit containing those existing user changes before feature code is added.

- [ ] **Step 1: Inspect the exact local changes**

Run:

```bash
git -C /home/kallum/code/midi diff -- x-touch.py
git -C /home/kallum/code/midi diff --no-index /dev/null /home/kallum/code/midi/midi_debug.py
```

Expected: the tracked diff changes knob 2 from Google Chrome to Vivaldi; the second command displays only the existing diagnostic script.

- [ ] **Step 2: Commit only the preserved customization files**

Run:

```bash
git -C /home/kallum/code/midi add x-touch.py midi_debug.py
git -C /home/kallum/code/midi commit -m "chore: preserve local controller configuration"
```

Expected: commit succeeds without staging either design document or implementation plan.

- [ ] **Step 3: Verify the preserved baseline**

Run:

```bash
git -C /home/kallum/code/midi show --stat --oneline HEAD
git -C /home/kallum/code/midi diff pre-migration-2026-07-25 -- x-touch.py midi_debug.py
```

Expected: only `x-touch.py` and `midi_debug.py` are in the commit; the diff retains the Vivaldi mapping and diagnostic script.

### Task 3: Add Tested Default-Microphone Control

**Files:**
- Create: `tests/test_x_touch.py`
- Modify: `x-touch.py` (`VolumeOSD`, audio helpers, MIDI dispatch, and polling loop)

**Interfaces:**
- Consumes: `subprocess.run`, an OSD object exposing `show_status(label: str, status: str)`, and raw three-byte MIDI message lists.
- Produces:
  - `VolumeOSD.show_status(label: str, status: str) -> None`
  - `toggle_default_microphone(osd, runner=subprocess.run) -> bool`
  - `handle_midi_message(message: list[int], osd) -> None`
  - Constants `CONTROL_CHANGE = 0xB0`, `NOTE_ON = 0x90`, and `MIC_MUTE_NOTE = 8`

- [ ] **Step 1: Create the test module loader and microphone-helper tests**

Create `tests/test_x_touch.py` with:

```python
import importlib.util
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch


SCRIPT_PATH = Path(__file__).parents[1] / "x-touch.py"
SPEC = importlib.util.spec_from_file_location("x_touch", SCRIPT_PATH)
x_touch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(x_touch)


class ToggleDefaultMicrophoneTests(unittest.TestCase):
    def setUp(self):
        self.osd = Mock()

    def test_reports_muted_after_successful_toggle(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.CompletedProcess([], 0, "Mute: yes\n", ""),
        ])

        result = x_touch.toggle_default_microphone(self.osd, runner=runner)

        self.assertTrue(result)
        self.assertEqual(
            runner.call_args_list,
            [
                call(
                    ["pactl", "set-source-mute", "@DEFAULT_SOURCE@", "toggle"],
                    check=True,
                    capture_output=True,
                    text=True,
                ),
                call(
                    ["pactl", "get-source-mute", "@DEFAULT_SOURCE@"],
                    check=True,
                    capture_output=True,
                    text=True,
                ),
            ],
        )
        self.osd.show_status.assert_called_once_with("Microphone", "Muted")

    def test_reports_unmuted_after_successful_toggle(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.CompletedProcess([], 0, "Mute: no\n", ""),
        ])

        result = x_touch.toggle_default_microphone(self.osd, runner=runner)

        self.assertTrue(result)
        self.osd.show_status.assert_called_once_with("Microphone", "Unmuted")

    def test_reports_error_without_terminating_on_pactl_failure(self):
        runner = Mock(side_effect=subprocess.CalledProcessError(1, ["pactl"]))

        result = x_touch.toggle_default_microphone(self.osd, runner=runner)

        self.assertFalse(result)
        self.osd.show_status.assert_called_once_with("Microphone", "Error")

    def test_reports_error_for_unrecognised_mute_output(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.CompletedProcess([], 0, "unexpected\n", ""),
        ])

        result = x_touch.toggle_default_microphone(self.osd, runner=runner)

        self.assertFalse(result)
        self.osd.show_status.assert_called_once_with("Microphone", "Error")
```

- [ ] **Step 2: Run the helper tests and verify they fail**

Run:

```bash
/home/kallum/midivenv/bin/python -m unittest tests.test_x_touch.ToggleDefaultMicrophoneTests -v
```

Expected: FAIL because `toggle_default_microphone` does not exist.

- [ ] **Step 3: Add status OSD and microphone helper**

Add this method to `VolumeOSD` after `show`:

```python
    def show_status(self, label, status):
        self.label_var.set(f"{label}: {status}")
        self.canvas.delete("all")
        color = "#e74c3c" if status in {"Muted", "Error"} else "#48c774"
        self.canvas.create_rectangle(0, 0, 260, 12, outline="", fill=color)
        self._position()
        self.root.deiconify()
        if self._hide_after:
            self.root.after_cancel(self._hide_after)
        self._hide_after = self.root.after(OSD_HIDE_MS, self.root.withdraw)
```

Add this helper below the OSD class:

```python
def toggle_default_microphone(osd, runner=subprocess.run):
    try:
        runner(
            ["pactl", "set-source-mute", "@DEFAULT_SOURCE@", "toggle"],
            check=True,
            capture_output=True,
            text=True,
        )
        result = runner(
            ["pactl", "get-source-mute", "@DEFAULT_SOURCE@"],
            check=True,
            capture_output=True,
            text=True,
        )
        mute_output = result.stdout.strip().casefold()
        if mute_output == "mute: yes":
            status = "Muted"
        elif mute_output == "mute: no":
            status = "Unmuted"
        else:
            raise ValueError(f"Unexpected pactl output: {result.stdout!r}")
    except (OSError, subprocess.CalledProcessError, ValueError):
        osd.show_status("Microphone", "Error")
        return False

    osd.show_status("Microphone", status)
    return True
```

- [ ] **Step 4: Run the helper tests and verify they pass**

Run:

```bash
/home/kallum/midivenv/bin/python -m unittest tests.test_x_touch.ToggleDefaultMicrophoneTests -v
```

Expected: four tests PASS.

- [ ] **Step 5: Add MIDI-dispatch tests**

Append to `tests/test_x_touch.py`:

```python
class HandleMidiMessageTests(unittest.TestCase):
    def setUp(self):
        self.osd = Mock()

    def test_configured_top_left_button_press_toggles_microphone_once(self):
        with patch.object(x_touch, "toggle_default_microphone") as toggle:
            x_touch.handle_midi_message([0x9A, 8, 127], self.osd)
        toggle.assert_called_once_with(self.osd)

    def test_configured_top_left_button_release_does_not_toggle(self):
        with patch.object(x_touch, "toggle_default_microphone") as toggle:
            x_touch.handle_midi_message([0x8A, 8, 0], self.osd)
        toggle.assert_not_called()

    def test_other_button_does_not_toggle(self):
        with patch.object(x_touch, "toggle_default_microphone") as toggle:
            x_touch.handle_midi_message([0x90, 1, 127], self.osd)
        toggle.assert_not_called()

    def test_existing_mapped_knob_dispatch_is_unchanged(self):
        with patch.object(x_touch, "set_app_volume") as set_volume:
            x_touch.handle_midi_message([0xB0, 1, 64], self.osd)
        set_volume.assert_called_once_with("Vivaldi", 64, self.osd)

    def test_existing_focused_window_knob_dispatch_is_unchanged(self):
        with patch.object(x_touch, "set_focused_window_volume") as set_volume:
            x_touch.handle_midi_message([0xB0, 7, 64], self.osd)
        set_volume.assert_called_once_with(64, self.osd)
```

Add at the end:

```python
if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 6: Run the dispatch tests and verify they fail**

Run:

```bash
/home/kallum/midivenv/bin/python -m unittest tests.test_x_touch.HandleMidiMessageTests -v
```

Expected: FAIL because `handle_midi_message` does not exist.

- [ ] **Step 7: Add message classification and dispatch**

Add near the configuration constants in `x-touch.py`:

```python
CONTROL_CHANGE = 0xB0
NOTE_ON = 0x90
MIC_MUTE_NOTE = 8
```

Add above `main()`:

```python
def handle_midi_message(message, osd):
    message_type = message[0] & 0xF0

    if message_type == CONTROL_CHANGE:
        control = message[1] + 1
        value = message[2]
        if control in knob_apps:
            set_app_volume(knob_apps[control], value, osd)
        elif control == 8:
            set_focused_window_volume(value, osd)
    elif (
        message_type == NOTE_ON
        and message[1] == MIC_MUTE_NOTE
        and message[2] > 0
    ):
        toggle_default_microphone(osd)
```

Replace the existing inline Control Change block inside `poll_midi()`:

```python
            message, _delta = msg
            handle_midi_message(message, osd)
```

- [ ] **Step 8: Run the complete suite and syntax check**

Run:

```bash
/home/kallum/midivenv/bin/python -m unittest discover -s tests -v
/home/kallum/midivenv/bin/python -m py_compile x-touch.py midi_debug.py tests/test_x_touch.py
```

Expected: nine tests PASS and compilation exits 0.

- [ ] **Step 9: Review the feature diff and commit**

Run:

```bash
git -C /home/kallum/code/midi diff --check
git -C /home/kallum/code/midi diff -- x-touch.py tests/test_x_touch.py
git -C /home/kallum/code/midi add x-touch.py tests/test_x_touch.py
git -C /home/kallum/code/midi commit -m "feat: toggle default microphone from MIDI button"
```

Expected: no whitespace errors; the commit contains only the controller and its tests.

### Task 4: Cut Over Autostart, Verify Hardware, and Retire the Old Copy

**Files:**
- Modify: `/home/kallum/.config/autostart/xtouch.desktop:5`
- Retire after all gates pass: `/home/kallum/Midi-controller`

**Interfaces:**
- Consumes: Passing controller checkout at `/home/kallum/code/midi`, interpreter `/home/kallum/midivenv/bin/python`, current GNOME session, X-Touch MINI, and default audio source.
- Produces: Live controller process using the destination script and a recoverably trashed old checkout.

- [ ] **Step 1: Re-run pre-cutover verification**

Run:

```bash
/home/kallum/midivenv/bin/python -m unittest discover -s /home/kallum/code/midi/tests -v
/home/kallum/midivenv/bin/python -m py_compile /home/kallum/code/midi/x-touch.py
git -C /home/kallum/code/midi status --short --branch
```

Expected: nine tests PASS, compilation exits 0, and no unexpected working-tree changes exist.

- [ ] **Step 2: Back up and update the autostart entry**

Copy the current file to `/tmp/xtouch.desktop.pre-migration`, then apply this exact one-line change:

```diff
-Exec=/home/kallum/midivenv/bin/python /home/kallum/Midi-controller/x-touch.py
+Exec=/home/kallum/midivenv/bin/python /home/kallum/code/midi/x-touch.py
```

Run:

```bash
desktop-file-validate /home/kallum/.config/autostart/xtouch.desktop
rg -n '^Exec=' /home/kallum/.config/autostart/xtouch.desktop
```

Expected: validation exits 0 and the Exec line contains `/home/kallum/code/midi/x-touch.py`.

- [ ] **Step 3: Resolve and stop only the old controller process**

Run:

```bash
pgrep -af '^/home/kallum/midivenv/bin/python /home/kallum/Midi-controller/x-touch.py$'
```

Expected: exactly one PID. Send `TERM` to that exact numeric PID, wait briefly, and confirm the same `pgrep` returns no matches. If zero or multiple matches appear initially, stop and investigate rather than using a broad `pkill`.

- [ ] **Step 4: Start the destination controller**

Run in the graphical user session:

```bash
nohup /home/kallum/midivenv/bin/python /home/kallum/code/midi/x-touch.py >/tmp/xtouch-midi.log 2>&1 &
```

Expected: the command returns a PID and `/tmp/xtouch-midi.log` contains `Listening to X-TOUCH MINI MIDI 1...`.

- [ ] **Step 5: Verify the live process path**

Run:

```bash
pgrep -af '^/home/kallum/midivenv/bin/python /home/kallum/code/midi/x-touch.py$'
```

Expected: exactly one running destination process and no source-path process.

- [ ] **Step 6: Verify existing knob behaviour with the user**

Ask the user to turn one currently mapped knob while its application is producing audio.

Expected: the application's volume changes and the existing percentage OSD appears. If not, stop, terminate the destination process, restore `/tmp/xtouch.desktop.pre-migration`, and restart the source script.

- [ ] **Step 7: Verify top-row button 1 with the user**

Record the initial state:

```bash
pactl get-default-source
pactl get-source-mute @DEFAULT_SOURCE@
```

Ask the user to press top-row button 1 once, then run:

```bash
pactl get-source-mute @DEFAULT_SOURCE@
```

Expected: the state changes and the OSD says `Microphone: Muted` or `Microphone: Unmuted`. Ask the user to press it once more and confirm the state returns to its initial value.

- [ ] **Step 8: Compare the retained source with the verified snapshot**

Run:

```bash
git -C /home/kallum/Midi-controller rev-parse HEAD
git -C /home/kallum/code/midi rev-parse pre-migration-2026-07-25^{}
diff -qr --exclude='__pycache__' --exclude='*.pyc' --exclude='docs' /home/kallum/Midi-controller /home/kallum/code/midi
```

Expected: the source HEAD equals the destination's `pre-migration-2026-07-25` tag. Differences are limited to the explicitly reviewed feature, tests, preserved-customization commit state, and generated caches. Investigate any unrelated difference before removal.

- [ ] **Step 9: Retire the old checkout recoverably**

First resolve the exact path:

```bash
readlink -f /home/kallum/Midi-controller
test "$(readlink -f /home/kallum/Midi-controller)" = "/home/kallum/Midi-controller"
```

Expected: both commands succeed with the exact source path. Then move it to the desktop trash:

```bash
gio trash /home/kallum/Midi-controller
```

Expected: the source path no longer exists and can be restored from Trash if needed.

- [ ] **Step 10: Final verification**

Run:

```bash
pgrep -af '^/home/kallum/midivenv/bin/python /home/kallum/code/midi/x-touch.py$'
rg -n '^Exec=' /home/kallum/.config/autostart/xtouch.desktop
/home/kallum/midivenv/bin/python -m unittest discover -s /home/kallum/code/midi/tests -v
git -C /home/kallum/code/midi status --short --branch
```

Expected: one destination process, destination autostart path, nine passing tests, and only the expected uncommitted plan document if it was not committed during planning.
