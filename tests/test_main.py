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

    def prompts(self):
        return "\n".join(call.args[0] for call in self.input.call_args_list)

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

    def test_ios_commands_for_two_routers(self):
        output = self.run_app("vlsm", "192.168.1.0/24", "Sales 50, R1-R2 2", "",
                              "R1", "g0/0", "s0/0/0", "", "R2", "", "s0/0/0", "")
        r1, r2 = output.split("---->Cisco IOS commands for ")[1:]
        self.assertIn(" ip address 192.168.1.1 255.255.255.192\n", r1)
        self.assertIn(" ip address 192.168.1.65 255.255.255.252\n", r1)
        self.assertIn(" ip address 192.168.1.66 255.255.255.252\n", r2)
        self.assertNotIn("GigabitEthernet", r2)
        log = self.log.read_text(encoding="utf-8")
        self.assertIn("commands for R1:", log)
        self.assertIn("commands for R2:", log)
        self.assertIn("'vlsm'", self.input.call_args.args[0])

    def test_ios_vlan_subinterfaces(self):
        output = self.run_app("vlsm", "192.168.1.0/24", "Sales 50, IT 20", "",
                              "R1", "g0/0.10", "gig0/0.10", "g0/0.20", "", "")
        self.assertIn("GigabitEthernet0/0.10 is already used for Sales", output)
        self.assertIn(" encapsulation dot1Q 10\n ip address 192.168.1.1 255.255.255.192\n", output)
        self.assertIn(" encapsulation dot1Q 20\n ip address 192.168.1.65 255.255.255.224\n", output)

    def test_switch_commands(self):
        output = self.run_app("vlsm", "192.168.1.0/24", "Sales 50, IT 20", "",
                              "R1", "g0/0.10", "g0/0.20", "",
                              "r1", "S1", "", "g0/1-2", "fa0/1-10", "fa0/10", "fa0/11-20",
                              "s1", "S2", "g0/1", "", "fa0/1", "",
                              "R2", "", "", "")
        self.assertEqual(output.count("ERROR"), 4)
        self.assertIn("r1 already has its commands", output)
        self.assertIn("s1 already has its commands", output)
        self.assertIn("S1 needs at least one trunk port", output)
        self.assertIn("'fa0/10' is already used on this switch", output)
        s1, s2 = output.split("---->Cisco IOS commands for S")[1:]
        self.assertIn("interface range GigabitEthernet0/1 - 2\n switchport mode trunk\n", s1)
        self.assertRegex(s1, r"range FastEthernet0/1 - 10\n switchport mode access\n switchport access vlan 10\n")
        self.assertRegex(s1, r"range FastEthernet0/11 - 20\n switchport mode access\n switchport access vlan 20\n")
        self.assertIn("vlan 10\n name Sales\n", s2)
        self.assertNotIn("access vlan 10", s2)
        self.assertIn("commands for S2:", self.log.read_text(encoding="utf-8"))
        self.assertIn("'vlsm'", self.input.call_args.args[0])

    def test_switches_are_asked_for_every_router_port_with_vlans(self):
        output = self.run_app("vlsm", "192.168.1.0/24", "A 50, B 20, C 10", "",
                              "R1", "g0/0.10", "g0/1.10", "g0/2", "", "", "", "")
        self.assertIn("connected to R1 GigabitEthernet0/0, VLANs: 10 A.", output)
        self.assertIn("connected to R1 GigabitEthernet0/1, VLANs: 10 B.", output)
        self.assertEqual(output.count("Switches connected"), 2)

    def test_dhcp(self):
        output = self.run_app("vlsm", "192.168.1.0/24", "Sales 50, IT 30, Lab 5, R1-R2 2", "",
                              "R1", "g0/0", "g0/1", "", "g0/2", "3", "1, 2", "8.8.8", "8.8.8.8",
                              "R2", "g0/0", "g0/1", "", "g0/2", "s0/0/0", "1", "", "")
        self.assertIn("R1 DHCP for subnets: 1 Sales, 2 IT (example", self.prompts())
        self.assertIn("R2 DHCP for subnets: 1 Lab (example", self.prompts())
        for error in ("Invalid choice: '3'", "Invalid IP address", "DHCP gives out all the other addresses of IT"):
            self.assertEqual(output.count(error), 1)
        r1, r2 = output.split("---->Cisco IOS commands for R")[1:]
        self.assertIn("ip dhcp excluded-address 192.168.1.1 192.168.1.10\nip dhcp excluded-address 192.168.1.65\n", r1)
        self.assertEqual(r1.count(" dns-server 8.8.8.8\n"), 2)
        self.assertIn(" ip address 192.168.1.2 255.255.255.192\n", r2)
        self.assertIn("ip dhcp pool Lab\n network 192.168.1.96 255.255.255.248\n default-router 192.168.1.97\n exit\n", r2)

    def test_dhcp_is_not_offered_without_suitable_subnets(self):
        self.run_app("vlsm", "192.168.1.0/24", "A 50, B 20, R1-R2 2", "", "R1", "s0/0/0", "lo0", "g0/0", "")
        self.assertNotIn("DHCP", self.prompts())

    def test_ios_errors_ask_again(self):
        output = self.run_app("vlsm", "192.168.1.0/24", "A 50, B 20", "",
                              "R 1", "R1", "x0", "g0/0", "gig0/0", "g0/1", "", "r1", "R2", "", "")
        self.assertEqual(output.count("ERROR"), 4)
        self.assertIn("GigabitEthernet0/0 is already used for A", output)
        self.assertIn("r1 already has its commands", output)
        self.assertIn("R2 is not connected to any subnet", output)
        self.assertRegex(output, r"interface GigabitEthernet0/1\n description B\n ip address 192\.168\.1\.65 ")

    def test_unwritable_log_still_shows_result(self):
        self.log.mkdir()
        output = self.run_app("10.0.0.1/24")
        self.assertIn("10.0.0.255", output)
        self.assertIn("WARNING: the result was not saved", output)


if __name__ == "__main__":
    unittest.main()
