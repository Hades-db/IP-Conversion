def print_welcome_message():
    print("=== Cisco Packet Tracer Subnet Calculator Initialized ===")
    print("Type 'vlsm' to split a network into subnets of different sizes.")
    print("Type 'exit' or press Ctrl+C to exit the program.\n")


def format_results(data: dict) -> str:
    broadcast = data["broadcast_ip"] or f"none (a /{data['prefix']} has no broadcast address)"
    return "\n".join([
        f"---->Your IP-Address in BIN-code:\n        {data['ip_bin']} = {data['ip_dec']}",
        f"---->Your subnet mask in BIN-code:\n        {data['mask_bin']} = {data['mask_dec']} (/{data['prefix']})",
        f"---->Wildcard mask (for ACL and OSPF):\n        {data['wildcard']}",
        f"------------>How many zeros in the subnet mask BIN-code:\n                {data['zeros']}",
        f"-------------------->Total number of IP addresses in the network:\n                        {data['total']}",
        f"-------------------->Number of usable host addresses:\n                        {data['hosts']}",
        f"---------------------------->Result of logical multiplication:\n                                {data['and_result']}",
        f"---------------------------->It's Your Network address:\n                        {data['net_addr']}",
        f"-------------------->First address in network:\n                {data['first_ip']}",
        f"------------>Last ip address:\n        {data['last_ip']}",
        f"---->Broadcast ip address:\n{broadcast}\n",
    ])


def format_vlsm(plan: dict) -> str:
    network = plan["network"]
    rows = [("Subnet", "Needed", "Usable", "Network", "Mask", "First IP", "Last IP", "Broadcast")]
    for subnet in plan["subnets"]:
        rows.append((
            subnet["name"], str(subnet["needed"]), str(subnet["hosts"]),
            f"{subnet['net_addr']}/{subnet['prefix']}", subnet["mask_dec"],
            subnet["first_ip"], subnet["last_ip"], subnet["broadcast_ip"],
        ))
    widths = [max(map(len, column)) for column in zip(*rows)]
    lines = ["  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip() for row in rows]
    lines.insert(1, "-" * max(map(len, lines)))

    free = f"{plan['free']} ({plan['free_first']} - {plan['free_last']})" if plan["free"] else "0"
    return "\n".join([
        f"---->VLSM plan for {network['net_addr']}/{network['prefix']}:",
        "",
        *lines,
        "",
        f"Used addresses: {plan['used']} of {network['total']}",
        f"Free addresses: {free}\n",
    ])


def format_commands(hostname: str, commands: list) -> str:
    return "\n".join([f"---->Cisco IOS commands for {hostname}:", "", *commands, ""])
