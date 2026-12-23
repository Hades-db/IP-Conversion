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

    def test_vlsm_plan_is_printed_and_logged(self):
        output = self.run_app("VLSM", "192.168.1.0", "/24", "IT 20", "Sales 50, 2", "")
        log = self.log.read_text(encoding="utf-8")
        for text in (output, log):
            self.assertRegex(text, r"Sales +50 +62 +192\.168\.1\.0/26 ")
            self.assertRegex(text, r"IT +20 +30 +192\.168\.1\.64/27 ")
            self.assertRegex(text, r"Subnet 3 +2 +2 +192\.168\.1\.96/30 ")

    def test_vlsm_errors_keep_entered_subnets(self):
        output = self.run_app("vlsm", "999.1.1.1/24", "192.168.1.0/24", "Sales 100", "Huge 200", "oops", "IT 50", "")
        self.assertEqual(output.count("ERROR"), 3)
        self.assertIn("a /23 network would be enough", output)
        self.assertRegex(output, r"Sales +100 .*\nIT +50 ")
        self.assertNotRegex(output, r"Huge +200 ")

    def test_empty_lines_leave_vlsm_without_a_report(self):
        for lines in (["vlsm", ""], ["vlsm", "10.0.0.0/24", ""], ["vlsm", "10.0.0.0", "", ""]):
            with self.subTest(lines=lines):
                self.run_app(*lines)
                self.assertFalse(self.log.exists())
                self.assertIn("vlsm", self.input.call_args.args[0])

    def test_unwritable_log_still_shows_result(self):
        self.log.mkdir()
        output = self.run_app("10.0.0.1/24")
        self.assertIn("10.0.0.255", output)
        self.assertIn("WARNING: the result was not saved", output)


if __name__ == "__main__":
    unittest.main()
