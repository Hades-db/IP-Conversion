import re
from ipaddress import IPv4Address

INTERFACE_TYPES = ("Ethernet", "FastEthernet", "GigabitEthernet", "TenGigabitEthernet",
                   "Serial", "Loopback", "Vlan", "Port-channel")


def parse_hostname(text: str) -> str:
    if not re.fullmatch(r"[A-Za-z](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", text):
        raise ValueError(f"Invalid router name: '{text}' must start with a letter and "
                         "have only Latin letters, digits and hyphens, example: R1")
    return text


def parse_interface(text: str) -> str:
    """Expand a short interface name the way IOS does: g0/0 -> GigabitEthernet0/0."""
    if re.search(r"[0-9]\.[0-9]", text):
        raise ValueError(f"'{text}' is a subinterface (VLAN), only whole interfaces are supported")
    match = re.fullmatch(r"([A-Za-z-]+) *([0-9]+(?:/[0-9]+){0,3})", text)
    if match:
        for name in INTERFACE_TYPES:
            if name.lower().startswith(match[1].lower()):
                return name + match[2]
    raise ValueError(f"Invalid interface: '{text}', examples: g0/0, fa0/1, s0/0/0")


def router_address(subnet: dict, position: int) -> str:
    """Address of a router in the subnet: the first router gets the first usable IP, and so on."""
    if position >= subnet["hosts"]:
        raise ValueError(f"{subnet['name']} has no free addresses for one more router")
    return str(IPv4Address(subnet["first_ip"]) + position)


def router_commands(hostname: str, links: dict) -> list:
    """Build IOS commands from {interface: (subnet, address)}."""
    commands = ["enable", "configure terminal", f"hostname {hostname}"]
    for interface, (subnet, address) in links.items():
        commands.append(f"interface {interface}")
        name = subnet["name"]
        # The IOS console takes only ASCII text, and '?' there opens the help.
        if name.isascii() and name.isprintable() and "?" not in name:
            commands.append(f" description {name}")
        commands += [f" ip address {address} {subnet['mask_dec']}", " no shutdown", " exit"]
    commands.append("router ospf 1")
    commands += [f" network {subnet['net_addr']} {subnet['wildcard']} area 0" for subnet, _ in links.values()]
    commands.append("end")
    return commands
