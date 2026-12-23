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
    """Expand a short interface name the way IOS does: g0/0.10 -> GigabitEthernet0/0.10."""
    match = re.fullmatch(r"([A-Za-z-]+) *([0-9]+(?:/[0-9]+){0,3})(?:\.([0-9]+))?", text)
    name = match and next((t for t in INTERFACE_TYPES if t.lower().startswith(match[1].lower())), None)
    if not name:
        raise ValueError(f"Invalid interface: '{text}', examples: g0/0, fa0/1, s0/0/0, g0/0.10 (VLAN 10)")
    if not match[3]:
        return name + match[2]

    # The subinterface number is used as the VLAN number.
    if name in ("Serial", "Loopback", "Vlan"):
        raise ValueError(f"Invalid interface: '{text}', VLAN subinterfaces exist only on Ethernet interfaces")
    vlan = int(match[3])
    if not 1 <= vlan <= 4094:
        raise ValueError(f"Invalid interface: '{text}', the VLAN number must be from 1 to 4094")
    return f"{name}{match[2]}.{vlan}"


def router_address(subnet: dict, position: int) -> str:
    """Address of a router in the subnet: the first router gets the first usable IP, and so on."""
    if position >= subnet["hosts"]:
        raise ValueError(f"{subnet['name']} has no free addresses for one more router")
    return str(IPv4Address(subnet["first_ip"]) + position)


def router_commands(hostname: str, links: dict) -> list:
    """Build IOS commands from {interface: (subnet, address)}."""
    commands = ["enable", "configure terminal", f"hostname {hostname}"]
    enabled = set(links)
    for interface, (subnet, address) in links.items():
        physical, _, vlan = interface.partition(".")
        # Subinterfaces work only when their physical interface is turned on.
        if physical not in enabled:
            commands += [f"interface {physical}", " no shutdown", " exit"]
            enabled.add(physical)
        commands.append(f"interface {interface}")
        name = subnet["name"]
        # The IOS console takes only ASCII text, and '?' there opens the help.
        if name.isascii() and name.isprintable() and "?" not in name:
            commands.append(f" description {name}")
        if vlan:
            commands.append(f" encapsulation dot1Q {vlan}")
        commands.append(f" ip address {address} {subnet['mask_dec']}")
        if not vlan:
            commands.append(" no shutdown")
        commands.append(" exit")
    commands.append("router ospf 1")
    commands += [f" network {subnet['net_addr']} {subnet['wildcard']} area 0" for subnet, _ in links.values()]
    commands.append("end")
    return commands
