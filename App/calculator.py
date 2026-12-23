from ipaddress import AddressValueError, IPv4Address

ALL_ONES = 0xFFFFFFFF


def parse_ip(text: str) -> IPv4Address:
    try:
        return IPv4Address(text.strip())
    except AddressValueError as e:
        raise ValueError(f"Invalid IP address: {e}") from None


def parse_mask(text: str) -> IPv4Address:
    """Accept a dotted mask (255.255.255.0) or a prefix length (/24 or 24)."""
    text = text.strip()
    prefix = text.removeprefix("/").strip()

    if prefix.isascii() and prefix.isdigit():
        if int(prefix) > 32:
            raise ValueError(f"Invalid subnet mask: prefix must be from 0 to 32, got '{text}'")
        host_bits = 32 - int(prefix)
        return IPv4Address(ALL_ONES >> host_bits << host_bits)

    try:
        mask = IPv4Address(prefix)
    except AddressValueError as e:
        raise ValueError(f"Invalid subnet mask: {e}") from None

    # In a real mask the zeros are all on the right, so the inverted value is 2^n - 1.
    wildcard = int(mask) ^ ALL_ONES
    if wildcard & (wildcard + 1):
        raise ValueError(f"Invalid subnet mask: '{text}' must be ones followed by zeros in binary")
    return mask


def to_bin(address: IPv4Address) -> str:
    return ".".join(format(octet, "08b") for octet in address.packed)


def calculate(ip_text: str, mask_text: str) -> dict:
    ip = parse_ip(ip_text)
    mask = parse_mask(mask_text)

    mask_bin = to_bin(mask)
    zeros = mask_bin.count("0")
    total = 2 ** zeros

    wildcard = IPv4Address(int(mask) ^ ALL_ONES)
    network = IPv4Address(int(ip) & int(mask))
    last_address = IPv4Address(int(network) | int(wildcard))

    if zeros >= 2:
        hosts = total - 2
        first_ip, last_ip = network + 1, last_address - 1
        broadcast_ip = str(last_address)
    else:
        # /31 (point-to-point link, RFC 3021) and /32 (single host):
        # every address is usable and there is no broadcast address.
        hosts = total
        first_ip, last_ip = network, last_address
        broadcast_ip = None

    return {
        "ip_dec": str(ip), "ip_bin": to_bin(ip),
        "mask_dec": str(mask), "mask_bin": mask_bin,
        "prefix": 32 - zeros, "wildcard": str(wildcard),
        "zeros": zeros, "total": total, "hosts": hosts,
        "and_result": to_bin(network), "net_addr": str(network),
        "first_ip": str(first_ip), "last_ip": str(last_ip), "broadcast_ip": broadcast_ip,
    }
