import random
import unittest
from ipaddress import IPv4Address, IPv4Network

from App.calculator import calculate
from App.ui import format_vlsm
from App.vlsm import parse_requirements, plan_vlsm


class ParseRequirementsTest(unittest.TestCase):
    def test_names_and_numbers(self):
        self.assertEqual(parse_requirements("Sales Dept 50, R1-R2 2 ,10"),
                         [("Sales Dept", 50), ("R1-R2", 2), ("", 10)])

    def test_invalid_input_is_rejected(self):
        for text, message in (
            ("Sales", "no number of hosts"), ("50 Sales", "no number of hosts"), ("Sales 50,", "no number of hosts"),
            ("Sales -5", "no number of hosts"), ("Sales 5.5", "no number of hosts"), ("Sales ٥", "no number of hosts"),
            ("Sales 0", "at least 1 host"), ("50 20 10", "separate subnets with commas"),
        ):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, message):
                parse_requirements(text)


class PlanVlsmTest(unittest.TestCase):
    def plan(self, network, requirements):
        return plan_vlsm(calculate(*network.split("/")), requirements)

    def test_typical_lab(self):
        plan = self.plan("192.168.1.77/24", [("IT", 20), ("Sales", 50), ("R1-R2", 2), ("", 100)])
        self.assertEqual(
            [(s["name"], s["needed"], s["hosts"], f"{s['net_addr']}/{s['prefix']}", s["mask_dec"],
              s["first_ip"], s["last_ip"], s["broadcast_ip"]) for s in plan["subnets"]],
            [
                ("Subnet 4", 100, 126, "192.168.1.0/25", "255.255.255.128",
                 "192.168.1.1", "192.168.1.126", "192.168.1.127"),
                ("Sales", 50, 62, "192.168.1.128/26", "255.255.255.192",
                 "192.168.1.129", "192.168.1.190", "192.168.1.191"),
                ("IT", 20, 30, "192.168.1.192/27", "255.255.255.224",
                 "192.168.1.193", "192.168.1.222", "192.168.1.223"),
                ("R1-R2", 2, 2, "192.168.1.224/30", "255.255.255.252",
                 "192.168.1.225", "192.168.1.226", "192.168.1.227"),
            ],
        )
        self.assertEqual((plan["used"], plan["free"], plan["free_first"], plan["free_last"]),
                         (228, 28, "192.168.1.228", "192.168.1.255"))

    def test_subnet_size_limits(self):
        for hosts, prefix in ((1, 30), (2, 30), (3, 29), (6, 29), (7, 28), (62, 26), (63, 25), (254, 24), (255, 23)):
            with self.subTest(hosts=hosts):
                self.assertEqual(self.plan("10.0.0.0/8", [("", hosts)])["subnets"][0]["prefix"], prefix)

    def test_network_can_be_filled_completely(self):
        plan = self.plan("192.168.1.0/24", [("", 126), ("", 62), ("", 62)])
        self.assertEqual((plan["used"], plan["free"]), (256, 0))
        self.assertIn("Free addresses: 0\n", format_vlsm(plan))

    def test_whole_address_space(self):
        self.assertEqual(self.plan("0.0.0.0/0", [("", 2 ** 32 - 2)])["subnets"][0]["prefix"], 0)

    def test_not_enough_space(self):
        with self.assertRaisesRegex(ValueError, "take 260 addresses.*has 256, a /23 network would be enough"):
            self.plan("192.168.1.0/24", [("", 126), ("", 126), ("", 2)])
        with self.assertRaisesRegex(ValueError, "has 2, a /30 network"):
            self.plan("10.0.0.0/31", [("", 1)])
        with self.assertRaisesRegex(ValueError, "has 4294967296$"):
            self.plan("0.0.0.0/0", [("", 2 ** 32 - 1)])

    def test_random_plans_are_valid(self):
        rng = random.Random(1)
        fitted = 0
        for _ in range(1000):
            base = IPv4Network((rng.getrandbits(32), rng.randint(8, 30)), strict=False)
            needs = [rng.randint(1, max(1, base.num_addresses // 3)) for _ in range(rng.randint(1, 8))]
            sizes = [next(2 ** n for n in range(2, 33) if 2 ** n - 2 >= hosts) for hosts in needs]
            with self.subTest(base=str(base), needs=needs):
                if sum(sizes) > base.num_addresses:
                    with self.assertRaisesRegex(ValueError, "Not enough space"):
                        self.plan(str(base), [("", hosts) for hosts in needs])
                    continue
                fitted += 1
                plan = self.plan(str(base), [("", hosts) for hosts in needs])
                # IPv4Network raises an error if a subnet does not start on its own boundary.
                nets = [IPv4Network(f"{s['net_addr']}/{s['prefix']}") for s in plan["subnets"]]
                self.assertEqual(sorted(s["needed"] for s in plan["subnets"]), sorted(needs))
                self.assertEqual([net.num_addresses for net in nets], sorted(sizes, reverse=True))
                self.assertTrue(all(net.subnet_of(base) for net in nets))
                self.assertTrue(all(a.broadcast_address + 1 == b.network_address for a, b in zip(nets, nets[1:])))
                if plan["free"]:
                    self.assertEqual(IPv4Address(plan["free_first"]), nets[-1].broadcast_address + 1)
                    self.assertEqual(IPv4Address(plan["free_last"]), base.broadcast_address)
        self.assertGreater(fitted, 200)


if __name__ == "__main__":
    unittest.main()
