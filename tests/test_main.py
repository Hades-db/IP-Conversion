import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import main


class MainTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = Path(folder.name) / "outputdata.txt"

    def run_app(self, *lines):
        """Run the program with the given input; input ends (EOF) after the last line."""
        output = io.StringIO()
        with (patch("builtins.input", side_effect=[*lines, EOFError]) as self.input,
              patch.object(main, "LOG_FILE", self.log), redirect_stdout(output)):
            main.main()
        return output.getvalue()

    def test_result_is_printed_and_logged(self):
        output = self.run_app("172.16.5.9", "255.255.0.0")
        self.assertIn("172.16.255.254", output)
        log = self.log.read_text(encoding="utf-8")
        self.assertRegex(log, r"^===== \d{4}-\d\d-\d\d \d\d:\d\d:\d\d =====\n")
        self.assertIn("172.16.255.254", log)

    def test_log_is_appended(self):
        self.run_app("10.0.0.1/24", "10.0.1.1/24")
        self.assertEqual(self.log.read_text(encoding="utf-8").count("====="), 4)

    def test_ip_with_prefix_skips_mask_prompt(self):
        self.assertIn("192.168.1.255", self.run_app("192.168.1.10/24"))
        self.assertEqual(self.input.call_count, 2)

    def test_exit_commands(self):
        for lines in (["exit"], ["QUIT"], ["q"], ["10.0.0.1", "exit"], []):
            with self.subTest(lines=lines):
                self.assertIn("Goodbye", self.run_app(*lines))
                self.assertFalse(self.log.exists())

    def test_ctrl_c_exits(self):
        self.assertIn("Goodbye", self.run_app(KeyboardInterrupt))

    def test_error_does_not_stop_the_program(self):
        output = self.run_app("999.1.1.1", "/24", "10.0.0.1/24")
        self.assertIn("ERROR: Invalid IP address", output)
        self.assertIn("10.0.0.255", output)

    def test_unwritable_log_still_shows_result(self):
        self.log.mkdir()
        output = self.run_app("10.0.0.1/24")
        self.assertIn("10.0.0.255", output)
        self.assertIn("WARNING: the result was not saved", output)


if __name__ == "__main__":
    unittest.main()
