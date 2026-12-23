from ipaddress import IPv4Address

from App.calculator import calculate


def parse_requirements(text: str) -> list:
    """Parse 'Sales 50, IT 20, 10' into [('Sales', 50), ('IT', 20), ('', 10)]."""
    requirements = []
    for item in text.split(","):
        *name_words, number = item.split() or [""]
        name = " ".join(name_words)
        if not (number.isascii() and number.isdigit()):
            raise ValueError(f"'{item.strip()}' has no number of hosts at the end, example: Sales 50")
        # '50 20 10' would otherwise silently become one subnet named '50 20'.
        if name.replace(" ", "").isdigit():
            raise ValueError(f"'{item.strip()}' is ambiguous, separate subnets with commas: 50, 20, 10")
        if int(number) < 1:
            raise ValueError(f"'{item.strip()}' must have at least 1 host")
        requirements.append((name, int(number)))
    return requirements


def block_bits(hosts: int) -> int:
    """Host bits of the smallest subnet with 2^n - 2 >= hosts (a /30 at the smallest)."""
    return (hosts + 1).bit_length()


def plan_vlsm(network: dict, requirements: list) -> dict:
    """Split a network (a calculate() result) into subnets, the largest first.

    Block sizes are powers of two, so in descending order every block
    starts on its own boundary and no space is lost between subnets.
    """
    named = [(name or f"Subnet {i}", hosts) for i, (name, hosts) in enumerate(requirements, 1)]
    named.sort(key=lambda item: item[1], reverse=True)

    used = sum(2 ** block_bits(hosts) for _, hosts in named)
    if used > network["total"]:
        larger_prefix = 32 - (used - 1).bit_length()
        hint = f", a /{larger_prefix} network would be enough" if larger_prefix >= 0 else ""
        raise ValueError(f"Not enough space: the subnets take {used} addresses, but "
                         f"{network['net_addr']}/{network['prefix']} has {network['total']}{hint}")

    start = IPv4Address(network["net_addr"])
    subnets = []
    offset = 0
    for name, hosts in named:
        bits = block_bits(hosts)
        subnets.append({"name": name, "needed": hosts, **calculate(str(start + offset), str(32 - bits))})
        offset += 2 ** bits

    free = network["total"] - used
    return {
        "network": network, "subnets": subnets, "used": used, "free": free,
        "free_first": str(start + used) if free else None,
        "free_last": str(start + (network["total"] - 1)) if free else None,
    }
