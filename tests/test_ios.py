import unittest
from ipaddress import IPv4Interface, IPv4Network

from App.calculator import calculate
from App.ios import (dhcp_commands, parse_choice, parse_hostname, parse_interface, parse_ports, reserve_addresses,
                     router_address, router_commands, switch_commands, trunk_vlans)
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
            ("g0/0.10", "GigabitEthernet0/0.10"), ("Gig0/0/1.4094", "GigabitEthernet0/0/1.4094"),
            ("fa 0/0.010", "FastEthernet0/0.10"), ("po1.1", "Port-channel1.1"),
        ):
            with self.subTest(text=text):
                self.assertEqual(parse_interface(text), expected)

    def test_invalid_interfaces_are_rejected(self):
        for text in ("g", "0/0", "x0/0", "g0/", "g0//1", "gigabitethernets0/0", "g٠/٠", "g0/0 up", "192.168.1.1",
                     "g0/0.", "g0/0.10.20", "g0/0.x"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "Invalid interface.*examples"):
                parse_interface(text)

    def test_invalid_vlans_are_rejected(self):
        for text in ("g0/0.0", "g0/0.4095", "g0/0.1002", "g0/0.1005"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "from 1 to 4094"):
                parse_interface(text)
        for text in ("s0/0/0.10", "lo0.10", "vlan10.10"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "only on Ethernet"):
                parse_interface(text)

    def test_switch_ports(self):
        ports = parse_ports("fa0/1-10, Gig0/2 ,fa0/12 - 13, g1/0/5-5", [])
        self.assertEqual([str(port) for port in ports], [
            "range FastEthernet0/1 - 10", "GigabitEthernet0/2", "range FastEthernet0/12 - 13", "GigabitEthernet1/0/5",
        ])

    def test_overlapping_switch_ports_are_rejected(self):
        used = parse_ports("fa0/5-10", [])
        for text in ("fa0/5", "fa0/10", "fa0/1-5", "fa0/10-12", "fa0/1-24", "fa0/6-7", "g0/1, g0/1", "g0/1-3, g0/2"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "already used"):
                parse_ports(text, used)
        self.assertEqual(len(parse_ports("fa0/1-4, fa0/11-24, g0/5, fa1/5", used)), 4)

    def test_invalid_switch_ports_are_rejected(self):
        for text in ("", "fa0/1,", "1-10", "x0/1", "fa0/1-", "fa0/10-1", "fa0/1-fa0/5", "g0/1.10", "s0/0/0", "vlan10", "po1"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "^Invalid"):
                parse_ports(text, [])

    def test_choice(self):
        for text, expected in (("all", [0, 1, 2]), ("ALL", [0, 1, 2]), ("3,1", [0, 2]), ("2 2", [1])):
            with self.subTest(text=text):
                self.assertEqual(parse_choice(text, 3), expected)
        for text in ("0", "4", "1-3", "yes", ",", "1, x", "١"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "from 1 to 3 or 'all'"):
                parse_choice(text, 3)

    def test_hostname(self):
        for text in ("R1", "r", "Branch-Office-2", "R" * 63):
            self.assertEqual(parse_hostname(text), text)
        for text in ("1R", "R 1", "R1-", "R_1", "Роутер", "R" * 64):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "Invalid device name"):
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

    def test_vlan_subinterfaces(self):
        sales, it, link = subnets("Sales 50, IT 20, R1-R2 2")
        commands = router_commands("R1", {
            "GigabitEthernet0/0.10": (sales, "192.168.1.1"),
            "GigabitEthernet0/0.20": (it, "192.168.1.65"),
            "GigabitEthernet0/1": (link, "192.168.1.97"),
        })
        self.assertEqual("\n".join(commands[3:-5]), """\
interface GigabitEthernet0/0
 no shutdown
 exit
interface GigabitEthernet0/0.10
 description Sales
 encapsulation dot1Q 10
 ip address 192.168.1.1 255.255.255.192
 exit
interface GigabitEthernet0/0.20
 description IT
 encapsulation dot1Q 20
 ip address 192.168.1.65 255.255.255.224
 exit
interface GigabitEthernet0/1
 description R1-R2
 ip address 192.168.1.97 255.255.255.252
 no shutdown
 exit""")

    def test_physical_interface_with_its_own_address_is_configured_once(self):
        sales, it = subnets("Sales 50, IT 20")
        for order in (("GigabitEthernet0/0", "GigabitEthernet0/0.20"), ("GigabitEthernet0/0.20", "GigabitEthernet0/0")):
            with self.subTest(order=order):
                commands = router_commands("R1", dict(zip(order, ((sales, "192.168.1.1"), (it, "192.168.1.65")))))
                self.assertEqual(commands.count("interface GigabitEthernet0/0"), 1)
                self.assertEqual(commands.count(" no shutdown"), 1)

    def test_vlan_1_is_native(self):
        (subnet,) = subnets("Office 50")
        for vlan, command in ((1, " encapsulation dot1Q 1 native"), (11, " encapsulation dot1Q 11")):
            with self.subTest(vlan=vlan):
                self.assertIn(command, router_commands("R1", {f"GigabitEthernet0/0.{vlan}": (subnet, "192.168.1.1")}))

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


class DhcpTest(unittest.TestCase):
    def test_reserved_addresses(self):
        for hosts, routers, reserved in ((50, 1, 10), (30, 1, 1), (28, 1, 3), (30, 2, 2), (31, 1, 10), (33, 12, 12)):
            with self.subTest(hosts=hosts, routers=routers):
                (subnet,) = subnets(f"A {hosts}")
                self.assertEqual(reserve_addresses(subnet, routers), reserved)

    def test_every_planned_host_gets_an_address(self):
        for hosts in range(3, 1023):
            (subnet,) = subnets(f"A {hosts}", "10.0.0.0", "/8")
            self.assertGreaterEqual(subnet["hosts"] - reserve_addresses(subnet, 1), hosts - 1)

    def test_routers_get_only_reserved_addresses(self):
        (subnet,) = subnets("Sales 28")
        self.assertEqual(router_address(subnet, 2, 3), "192.168.1.3")
        with self.assertRaisesRegex(ValueError, "DHCP gives out all the other addresses of Sales"):
            router_address(subnet, 3, 3)

    def test_commands(self):
        sales, it = subnets("Sales Dept 50, IT 30")
        commands = dhcp_commands([(sales, "192.168.1.1", 10), (it, "192.168.1.66", 1)], "8.8.8.8")
        self.assertEqual("\n".join(commands), """\
ip dhcp excluded-address 192.168.1.1 192.168.1.10
ip dhcp excluded-address 192.168.1.65
ip dhcp pool Sales_Dept
 network 192.168.1.0 255.255.255.192
 default-router 192.168.1.1
 dns-server 8.8.8.8
 exit
ip dhcp pool IT
 network 192.168.1.64 255.255.255.224
 default-router 192.168.1.66
 dns-server 8.8.8.8
 exit""")
        self.assertNotIn("dns-server", " ".join(dhcp_commands([(sales, "192.168.1.1", 10)])))
        self.assertIn("ip dhcp pool IT", router_commands("R1", {}, commands))

    def test_pool_names_are_unique(self):
        pools = [(subnet, subnet["first_ip"], 1) for subnet in subnets("LAN 60, lan 50, Бухгалтерия 20")]
        self.assertEqual([line for line in dhcp_commands(pools) if "pool" in line],
                         ["ip dhcp pool LAN", "ip dhcp pool NET-192.168.1.64", "ip dhcp pool NET-192.168.1.128"])


class SwitchCommandsTest(unittest.TestCase):
    def test_vlans_are_grouped_by_router_port(self):
        a, b, c, link = subnets("A 50, B 20, C 10, R1-R2 2")
        links = {"GigabitEthernet0/0.10": (a, ""), "GigabitEthernet0/1.10": (b, ""),
                 "GigabitEthernet0/0.20": (c, ""), "Serial0/0/0": (link, "")}
        self.assertEqual(trunk_vlans(links), {"GigabitEthernet0/0": {10: "A", 20: "C"}, "GigabitEthernet0/1": {10: "B"}})

    def test_commands(self):
        commands = switch_commands("S1", {10: "Sales Dept", 20: "IT"}, parse_ports("g0/1", []),
                                   {10: parse_ports("fa0/1-10, fa0/15", []), 20: []})
        self.assertEqual("\n".join(commands), """\
enable
configure terminal
hostname S1
vlan 10
 name Sales_Dept
 exit
vlan 20
 name IT
 exit
interface GigabitEthernet0/1
 switchport mode trunk
 exit
interface range FastEthernet0/1 - 10
 switchport mode access
 switchport access vlan 10
 exit
interface FastEthernet0/15
 switchport mode access
 switchport access vlan 10
 exit
end""")

    def test_vlan_names(self):
        vlans = {1: "Office", 10: "Бухгалтерия", 20: "A" * 40, 30: "A" * 32, 40: "Guests"}
        commands = switch_commands("S1", vlans, [], {})
        self.assertNotIn("vlan 1", commands)
        self.assertEqual([line for line in commands if line.startswith("vlan")], ["vlan 10", "vlan 20", "vlan 30", "vlan 40"])
        self.assertEqual([line for line in commands if " name" in line], [" name " + "A" * 32, " name Guests"])


if __name__ == "__main__":
    unittest.main()
