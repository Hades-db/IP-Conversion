import re
from ipaddress import IPv4Address
from typing import NamedTuple

INTERFACE_TYPES = ("Ethernet", "FastEthernet", "GigabitEthernet", "TenGigabitEthernet",
                   "Serial", "Loopback", "Vlan", "Port-channel")


class Ports(NamedTuple):
    """One switch port (first == last) or a range of ports."""
    prefix: str
    first: int
    last: int

    def __str__(self):
        name = f"{self.prefix}{self.first}"
        return name if self.first == self.last else f"range {name} - {self.last}"


def parse_hostname(text: str) -> str:
    if not re.fullmatch(r"[A-Za-z](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", text):
        raise ValueError(f"Invalid device name: '{text}' must start with a letter and "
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
    if not 1 <= vlan <= 4094 or 1002 <= vlan <= 1005:
        raise ValueError(f"Invalid interface: '{text}', the VLAN number must be from 1 to 4094, "
                         "except the reserved 1002-1005")
    return f"{name}{match[2]}.{vlan}"


def parse_ports(text: str, used: list) -> list:
    """Parse switch ports 'fa0/1-10, g0/2' that do not overlap the used ones."""
    ports = []
    for item in text.split(","):
        item = item.strip()
        match = re.fullmatch(r"(.+?)(?: *- *([0-9]+))?", item)
        name = parse_interface(match[1]) if match else ""
        if "Ethernet" not in name or "." in name:
            raise ValueError(f"Invalid switch port: '{item}', examples: fa0/1, fa0/1-10, g0/1")
        prefix, first = re.fullmatch(r"(.*?)([0-9]+)", name).groups()
        new = Ports(prefix, int(first), int(match[2] or first))
        if new.first > new.last:
            raise ValueError(f"Invalid switch port: '{item}', the range must go from the lower to the higher number")
        if any(new.prefix == old.prefix and new.first <= old.last and old.first <= new.last for old in used + ports):
            raise ValueError(f"'{item}' is already used on this switch")
        ports.append(new)
    return ports


def router_address(subnet: dict, position: int) -> str:
    """Address of a router in the subnet: the first router gets the first usable IP, and so on."""
    if position >= subnet["hosts"]:
        raise ValueError(f"{subnet['name']} has no free addresses for one more router")
    return str(IPv4Address(subnet["first_ip"]) + position)


def is_console_text(text: str) -> bool:
    """The IOS console takes only ASCII text, and '?' there opens the help."""
    return text.isascii() and text.isprintable() and "?" not in text


def trunk_vlans(links: dict) -> dict:
    """Group the VLANs by physical router port: {port: {vlan: subnet name}}."""
    trunks = {}
    for interface, (subnet, _) in links.items():
        physical, _, vlan = interface.partition(".")
        if vlan:
            trunks.setdefault(physical, {})[int(vlan)] = subnet["name"]
    return trunks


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
        if is_console_text(subnet["name"]):
            commands.append(f" description {subnet['name']}")
        if vlan:
            # VLAN 1 is the native VLAN of a trunk by default: switches send it without a tag.
            commands.append(f" encapsulation dot1Q {vlan}" + (" native" if vlan == "1" else ""))
        commands.append(f" ip address {address} {subnet['mask_dec']}")
        if not vlan:
            commands.append(" no shutdown")
        commands.append(" exit")
    commands.append("router ospf 1")
    commands += [f" network {subnet['net_addr']} {subnet['wildcard']} area 0" for subnet, _ in links.values()]
    commands.append("end")
    return commands


def switch_commands(hostname: str, vlans: dict, trunks: list, access: dict) -> list:
    """Build IOS commands from {vlan: name}, trunk ports and {vlan: access ports}."""
    commands = ["enable", "configure terminal", f"hostname {hostname}"]
    names = set()
    for vlan, name in vlans.items():
        if vlan == 1:
            continue  # It always exists and cannot be renamed.
        commands.append(f"vlan {vlan}")
        # A VLAN name is one word of up to 32 characters and must be unique.
        name = name.replace(" ", "_")[:32]
        if is_console_text(name) and name not in names:
            commands.append(f" name {name}")
            names.add(name)
        commands.append(" exit")
    for ports in trunks:
        commands += [f"interface {ports}", " switchport mode trunk", " exit"]
    for vlan, vlan_ports in access.items():
        for ports in vlan_ports:
            commands += [f"interface {ports}", " switchport mode access", f" switchport access vlan {vlan}", " exit"]
    commands.append("end")
    return commands
