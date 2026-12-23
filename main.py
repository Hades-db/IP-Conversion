from collections import Counter
from pathlib import Path

from App.calculator import calculate, parse_ip
from App.ios import (dhcp_commands, parse_choice, parse_hostname, parse_interface, parse_ports, reserve_addresses,
                     router_address, router_commands, switch_commands, trunk_vlans)
from App.logger import save_results_to_file
from App.ui import format_commands, format_results, format_vlsm, print_welcome_message
from App.vlsm import parse_requirements, plan_vlsm

LOG_FILE = Path(__file__).resolve().parent / "outputdata.txt"
EXIT_COMMANDS = {"exit", "quit", "q"}


def read_input(prompt: str) -> str:
    text = input(prompt).strip()
    if text.lower() in EXIT_COMMANDS:
        raise EOFError
    return text


def print_error(error):
    print(f"\nERROR: {error}. TRY AGAIN\n")


def read_network(text: str):
    """Calculate 'IP/mask' input, asking for a missing mask. None if no mask was given."""
    ip_text, slash, mask_text = text.partition("/")
    if not slash:
        mask_text = read_input("$:-Enter Subnet mask (255.255.255.0 or /24) ==> ")
        if not mask_text:
            return None
    return calculate(ip_text, mask_text)


def show_report(report: str):
    print(report)
    try:
        save_results_to_file(LOG_FILE, report)
    except OSError as e:
        print(f"WARNING: the result was not saved to {LOG_FILE.name}: {e}\n")


def ask(prompt: str, parse):
    """Repeat the question until parse() accepts the answer. None for an empty line."""
    while text := read_input(prompt):
        try:
            return parse(text)
        except ValueError as e:
            print_error(e)
    return None


def run_vlsm():
    """Ask for a network and its subnets; an empty line at any step goes on or back."""
    network = None
    while network is None:
        text = read_input("$:-Enter network to split (192.168.1.0/24) ==> ")
        if not text:
            return
        try:
            network = read_network(text)
        except ValueError as e:
            print_error(e)

    print("Enter a name and the number of hosts, count the router's IP too. Empty line = calculate.")
    requirements = []
    plan = None

    def add(text):
        # Plan after every line, so a subnet that does not fit is refused at once.
        updated = requirements + parse_requirements(text)
        return updated, plan_vlsm(network, updated)

    while answer := ask(f"$:-Subnet {len(requirements) + 1} (example: Sales 50) ==> ", add):
        requirements, plan = answer

    if plan:
        print()
        show_report(format_vlsm(plan))
        run_ios(plan["subnets"])


def ask_hostname(prompt: str, used: set):
    def parse(text):
        hostname = parse_hostname(text)
        if hostname.lower() in used:
            raise ValueError(f"{hostname} already has its commands")
        return hostname

    return ask(prompt, parse)


def run_ios(subnets: list):
    """Ask which interfaces connect each router to the subnets and show its commands."""
    print("Cisco IOS commands: enter each router and its interfaces. Empty router name = finish.")
    hostnames = set()
    routers_in = Counter()  # Network address: number of routers in the subnet.
    reserved = {}  # Network address: number of addresses that DHCP does not give out.
    while hostname := ask_hostname("$:-Router name (example: R1) ==> ", hostnames):
        links = {}
        for subnet in subnets:
            def parse(text):
                interface = parse_interface(text)
                if interface in links:
                    raise ValueError(f"{interface} is already used for {links[interface][0]['name']}")
                net_addr = subnet["net_addr"]
                return interface, router_address(subnet, routers_in[net_addr], reserved.get(net_addr))

            network = f"{subnet['name']} {subnet['net_addr']}/{subnet['prefix']}"
            answer = ask(f"$:-{hostname} interface for {network} "
                         "(g0/0, VLAN 10: g0/0.10, empty = not connected) ==> ", parse)
            if answer:
                interface, address = answer
                links[interface] = subnet, address
                routers_in[subnet["net_addr"]] += 1

        if not links:
            print(f"{hostname} is not connected to any subnet, nothing to configure.\n")
            continue
        hostnames.add(hostname.lower())
        dhcp = ask_dhcp(hostname, links, routers_in, reserved)
        print()
        show_report(format_commands(hostname, router_commands(hostname, links, dhcp)))
        for port, vlans in trunk_vlans(links).items():
            run_switches(f"{hostname} {port}", vlans, hostnames)


def ask_dhcp(hostname: str, links: dict, routers_in: Counter, reserved: dict) -> list:
    """Ask which subnets get their addresses from this router and build the DHCP commands."""
    # A /30 is a link between routers, and two DHCP servers would give out the same addresses.
    lans = [(subnet, address) for interface, (subnet, address) in links.items()
            if not interface.startswith(("Serial", "Loopback")) and subnet["net_addr"] not in reserved
            and subnet["hosts"] > max(2, routers_in[subnet["net_addr"]])]
    if not lans:
        return []
    names = ", ".join(f"{number} {subnet['name']}" for number, (subnet, _) in enumerate(lans, 1))
    chosen = ask(f"$:-{hostname} DHCP for subnets: {names} (example: 1, 2 or all, empty = none) ==> ",
                 lambda text: parse_choice(text, len(lans)))
    if not chosen:
        return []
    dns = ask("$:-DNS server for DHCP (example: 8.8.8.8, empty = none) ==> ", parse_ip)

    pools = []
    for subnet, address in (lans[i] for i in chosen):
        net_addr = subnet["net_addr"]
        reserved[net_addr] = reserve_addresses(subnet, routers_in[net_addr])
        pools.append((subnet, address, reserved[net_addr]))
    return dhcp_commands(pools, dns)


def run_switches(router_port: str, vlans: dict, hostnames: set):
    """Ask for the ports of the switches behind a router port with VLANs and show their commands."""
    vlan_names = ", ".join(f"{vlan} {name}" for vlan, name in vlans.items())
    print(f"Switches connected to {router_port}, VLANs: {vlan_names}. Empty switch name = finish.")
    while hostname := ask_hostname("$:-Switch name (example: S1) ==> ", hostnames):
        used = []

        def ask_ports(prompt):
            ports = ask(f"$:-{hostname} {prompt} ==> ", lambda text: parse_ports(text, used)) or []
            used.extend(ports)
            return ports

        while not (trunks := ask_ports("trunk ports to the router and other switches (example: g0/1)")):
            print_error(f"{hostname} needs at least one trunk port")
        access = {vlan: ask_ports(f"ports for VLAN {vlan} {name} (example: fa0/1-10, empty = none)")
                  for vlan, name in vlans.items()}

        hostnames.add(hostname.lower())
        print()
        show_report(format_commands(hostname, switch_commands(hostname, vlans, trunks, access)))


def run():
    while True:
        text = read_input("$:-Enter IP-Address (192.168.1.10 or 192.168.1.10/24) or 'vlsm' ==> ")
        if not text:
            continue
        if text.lower() == "vlsm":
            run_vlsm()
            continue
        try:
            data = read_network(text)
        except ValueError as e:
            print_error(e)
            continue
        if data:
            show_report(format_results(data))


def main():
    print_welcome_message()
    try:
        run()
    except (KeyboardInterrupt, EOFError):
        print("\nExiting program. Goodbye!")


if __name__ == "__main__":
    main()
