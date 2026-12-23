from pathlib import Path

from App.calculator import calculate
from App.ios import parse_hostname, parse_interface, router_address, router_commands
from App.logger import save_results_to_file
from App.ui import format_results, format_router, format_vlsm, print_welcome_message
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
    while True:
        text = read_input(f"$:-Subnet {len(requirements) + 1} (example: Sales 50) ==> ")
        if not text:
            break
        try:
            # Plan after every line, so a subnet that does not fit is refused at once.
            updated = requirements + parse_requirements(text)
            plan = plan_vlsm(network, updated)
            requirements = updated
        except ValueError as e:
            print_error(e)

    if plan:
        print()
        show_report(format_vlsm(plan))
        run_ios(plan["subnets"])


def run_ios(subnets: list):
    """Ask which interfaces connect each router to the subnets and show its commands."""
    print("Cisco IOS commands: enter each router and its interfaces. Empty router name = finish.")
    hostnames = set()
    routers_in = [0] * len(subnets)
    while True:
        text = read_input("$:-Router name (example: R1) ==> ")
        if not text:
            return
        try:
            hostname = parse_hostname(text)
            if hostname.lower() in hostnames:
                raise ValueError(f"{hostname} already has its commands")
        except ValueError as e:
            print_error(e)
            continue

        links = {}
        for i, subnet in enumerate(subnets):
            network = f"{subnet['name']} {subnet['net_addr']}/{subnet['prefix']}"
            prompt = f"$:-{hostname} interface for {network} (g0/0, VLAN 10: g0/0.10, empty = not connected) ==> "
            while text := read_input(prompt):
                try:
                    interface = parse_interface(text)
                    if interface in links:
                        raise ValueError(f"{interface} is already used for {links[interface][0]['name']}")
                    links[interface] = subnet, router_address(subnet, routers_in[i])
                except ValueError as e:
                    print_error(e)
                    continue
                routers_in[i] += 1
                break

        if links:
            hostnames.add(hostname.lower())
            print()
            show_report(format_router(hostname, router_commands(hostname, links)))
        else:
            print(f"{hostname} is not connected to any subnet, nothing to configure.\n")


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
