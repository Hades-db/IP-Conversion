import unittest
from ipaddress import IPv4Interface, IPv4Network

from App.calculator import calculate
from App.ios import parse_hostname, parse_interface, router_address, router_commands
from App.vlsm import parse_requirements, plan_vlsm


def subnets(requirements, network="192.168.1.0", mask="/24"):
    return plan_vlsm(calculate(network, mask), parse_requirements(requirements))["subnets"]


class ParseTest(unittest.TestCase):
    def test_interface_names_are_expanded(self):
        for text, expected in (
            ("g0/0", "GigabitEthernet0/0"), ("Gig0/1", "GigabitEthernet0/1"),
            ("GigabitEthernet 0/0/0", "GigabitEthernet0/0/0"), ("fa0/1", "FastEthernet0/1"),
            ("Se0/1/0", "Serial0/1/0"), ("e0", "Ethernet0"), ("te1/1/1", "TenGigabitEthernet1/1/1"),
            ("lo0", "Loopback0"), ("vlan 10", "Vlan10"), ("po1", "Port-channel1"),
        ):
            with self.subTest(text=text):
                self.assertEqual(parse_interface(text), expected)

    def test_invalid_interfaces_are_rejected(self):
        for text in ("g", "0/0", "x0/0", "g0/", "g0//1", "gigabitethernets0/0", "g٠/٠", "g0/0 up", "192.168.1.1"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_interface(text)
        with self.assertRaisesRegex(ValueError, "subinterface"):
            parse_interface("g0/0.10")

    def test_hostname(self):
        for text in ("R1", "r", "Branch-Office-2", "R" * 63):
            self.assertEqual(parse_hostname(text), text)
        for text in ("1R", "R 1", "R1-", "R_1", "Роутер", "R" * 64):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "Invalid router name"):
                parse_hostname(text)


class RouterCommandsTest(unittest.TestCase):
    def test_commands(self):
        sales, link = subnets("Sales Dept 50, R1-R2 2")
        commands = router_commands("R2", {
            "GigabitEthernet0/0": (sales, router_address(sales, 0)),
            "Serial0/0/0": (link, router_address(link, 1)),
        })
        self.assertEqual("\n".join(commands), """\
enable
configure terminal
hostname R2
interface GigabitEthernet0/0
 description Sales Dept
 ip address 192.168.1.1 255.255.255.192
 no shutdown
 exit
interface Serial0/0/0
 description R1-R2
 ip address 192.168.1.66 255.255.255.252
 no shutdown
 exit
router ospf 1
 network 192.168.1.0 0.0.0.63 area 0
 network 192.168.1.64 0.0.0.3 area 0
end""")

    def test_names_the_console_cannot_take_are_left_out(self):
        for name in ("Бухгалтерия", "Sales?", "Sa\x1bles"):
            with self.subTest(name=name):
                (subnet,) = subnets(f"{name} 5")
                commands = router_commands("R1", {"Vlan1": (subnet, "192.168.1.1")})
                self.assertFalse([line for line in commands if "description" in line])

    def test_addresses_and_ospf_networks_match_the_subnets(self):
        for subnet in subnets("5000, 700, 60, 9, 2", "172.16.0.0", "/16"):
            commands = router_commands("R1", {"Vlan1": (subnet, router_address(subnet, 1))})
            _, _, address, mask = next(line for line in commands if "ip address" in line).split()
            _, network, wildcard, *_ = next(line for line in commands if " network" in line).split()
            with self.subTest(subnet=subnet["name"]):
                # IPv4Network reads 0.0.0.63 as a wildcard mask.
                self.assertEqual(IPv4Interface(f"{address}/{mask}").network, IPv4Network(f"{network}/{wildcard}"))

    def test_every_router_gets_its_own_address(self):
        (link,) = subnets("R1-R2 2")
        self.assertEqual([router_address(link, i) for i in (0, 1)], ["192.168.1.1", "192.168.1.2"])
        with self.assertRaisesRegex(ValueError, "R1-R2 has no free addresses"):
            router_address(link, 2)


if __name__ == "__main__":
    unittest.main()
