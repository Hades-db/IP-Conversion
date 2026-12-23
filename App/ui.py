def print_welcome_message():
    print("=== Cisco Packet Tracer Subnet Calculator Initialized ===")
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
