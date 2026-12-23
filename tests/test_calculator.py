import random
import unittest
from ipaddress import IPv4Address, IPv4Network

from App.calculator import calculate


class CalculateTest(unittest.TestCase):
    def check(self, ip, mask, **expected):
        result = calculate(ip, mask)
        self.assertEqual({key: result[key] for key in expected}, expected)

    def test_class_c(self):
        self.check(
            "192.168.1.10", "255.255.255.0",
            ip_bin="11000000.10101000.00000001.00001010",
            mask_bin="11111111.11111111.11111111.00000000",
            and_result="11000000.10101000.00000001.00000000",
            prefix=24, zeros=8, total=256, hosts=254, wildcard="0.0.0.255",
            net_addr="192.168.1.0", first_ip="192.168.1.1",
            last_ip="192.168.1.254", broadcast_ip="192.168.1.255",
        )

    def test_range_crosses_octet_boundary(self):
        self.check("172.16.5.9", "255.255.0.0", net_addr="172.16.0.0", first_ip="172.16.0.1",
                   last_ip="172.16.255.254", broadcast_ip="172.16.255.255", hosts=65534)
        self.check("10.0.5.9", "255.255.254.0", net_addr="10.0.4.0", first_ip="10.0.4.1",
                   last_ip="10.0.5.254", broadcast_ip="10.0.5.255", hosts=510)

    def test_31_and_32_have_no_broadcast(self):
        self.check("10.0.0.1", "/31", total=2, hosts=2, first_ip="10.0.0.0",
                   last_ip="10.0.0.1", broadcast_ip=None)
        self.check("10.0.0.1", "/32", total=1, hosts=1, first_ip="10.0.0.1",
                   last_ip="10.0.0.1", broadcast_ip=None)

    def test_every_prefix_matches_ipaddress(self):
        rng = random.Random(1)
        for prefix in range(33):
            for _ in range(100):
                ip = str(IPv4Address(rng.getrandbits(32)))
                net = IPv4Network(f"{ip}/{prefix}", strict=False)
                usable = prefix < 31
                with self.subTest(ip=ip, prefix=prefix):
                    self.check(
                        ip, str(net.netmask),
                        prefix=prefix, wildcard=str(net.hostmask), total=net.num_addresses,
                        hosts=net.num_addresses - 2 if usable else net.num_addresses,
                        net_addr=str(net[0]),
                        first_ip=str(net[1] if usable else net[0]),
                        last_ip=str(net[-2] if usable else net[-1]),
                        broadcast_ip=str(net[-1]) if usable else None,
                    )

    def test_mask_notations_are_equivalent(self):
        expected = calculate("192.168.1.77", "255.255.255.192")
        for mask in ("/26", "26", " /26 ", "255.255.255.192 "):
            with self.subTest(mask=mask):
                self.assertEqual(calculate(" 192.168.1.77 ", mask), expected)

    def test_invalid_ip_is_rejected(self):
        for ip in ("", "abc", "999.1.1.1", "192.168.1", "1.2.3.4.5", "-1.2.3.4", "192.168.1.1_0", "010.1.1.1"):
            with self.subTest(ip=ip), self.assertRaisesRegex(ValueError, "Invalid IP address"):
                calculate(ip, "/24")

    def test_invalid_mask_is_rejected(self):
        for mask in ("", "/", "/33", "-1", "//24", "abc", "٢٤", "255.255.255", "255.0.255.0",
                     "0.0.0.255", "255.255.255.1", "256.0.0.0"):
            with self.subTest(mask=mask), self.assertRaisesRegex(ValueError, "Invalid subnet mask"):
                calculate("192.168.1.10", mask)


if __name__ == "__main__":
    unittest.main()
