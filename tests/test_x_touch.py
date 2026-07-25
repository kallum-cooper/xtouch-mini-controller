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
        self.toggle = getattr(
            x_touch,
            "toggle_default_microphone",
            lambda *_args, **_kwargs: self.fail(
                "toggle_default_microphone is not implemented"
            ),
        )

    def test_reports_muted_after_successful_toggle(self):
        runner = Mock(
            side_effect=[
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "Mute: yes\n", ""),
            ]
        )

        result = self.toggle(self.osd, runner=runner)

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
        runner = Mock(
            side_effect=[
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "Mute: no\n", ""),
            ]
        )

        result = self.toggle(self.osd, runner=runner)

        self.assertTrue(result)
        self.osd.show_status.assert_called_once_with("Microphone", "Unmuted")

    def test_reports_error_without_terminating_on_pactl_failure(self):
        runner = Mock(side_effect=subprocess.CalledProcessError(1, ["pactl"]))

        result = self.toggle(self.osd, runner=runner)

        self.assertFalse(result)
        self.osd.show_status.assert_called_once_with("Microphone", "Error")

    def test_reports_error_for_unrecognised_mute_output(self):
        runner = Mock(
            side_effect=[
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "unexpected\n", ""),
            ]
        )

        result = self.toggle(self.osd, runner=runner)

        self.assertFalse(result)
        self.osd.show_status.assert_called_once_with("Microphone", "Error")


class HandleMidiMessageTests(unittest.TestCase):
    def setUp(self):
        self.osd = Mock()
        self.handle = getattr(
            x_touch,
            "handle_midi_message",
            lambda *_args, **_kwargs: self.fail(
                "handle_midi_message is not implemented"
            ),
        )

    def test_configured_top_left_button_press_toggles_microphone_once(self):
        with patch.object(x_touch, "toggle_default_microphone") as toggle:
            self.handle([0x9A, 8, 127], self.osd)
        toggle.assert_called_once_with(self.osd)

    def test_configured_top_left_button_release_does_not_toggle(self):
        with patch.object(x_touch, "toggle_default_microphone") as toggle:
            self.handle([0x8A, 8, 0], self.osd)
        toggle.assert_not_called()

    def test_other_button_does_not_toggle(self):
        with patch.object(x_touch, "toggle_default_microphone") as toggle:
            self.handle([0x9A, 9, 127], self.osd)
        toggle.assert_not_called()

    def test_existing_mapped_knob_dispatch_is_unchanged(self):
        with patch.object(x_touch, "set_app_volume") as set_volume:
            self.handle([0xB0, 1, 64], self.osd)
        set_volume.assert_called_once_with("Vivaldi", 64, self.osd)

    def test_existing_focused_window_knob_dispatch_is_unchanged(self):
        with patch.object(x_touch, "set_focused_window_volume") as set_volume:
            self.handle([0xB0, 7, 64], self.osd)
        set_volume.assert_called_once_with(64, self.osd)


if __name__ == "__main__":
    unittest.main()
