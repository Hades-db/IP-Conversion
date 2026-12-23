<p align="center">
  <img src="banner.png" alt="IP-Conversion Banner" width="100%">
</p>

<div align="center">
  
# 🌐 IP & Subnet Calculator for Cisco Packet Tracer

</div>

A modular Python CLI utility designed to automate subnet calculations, IP conversions, and network boundary analysis. This tool was engineered specifically to streamline network design, VLSM planning, and configuration workflows inside **Cisco Packet Tracer**.


<div align="center">
  
## 🎯 The Core Problem & Solution

</div>

* **The Problem:** Configuring routers, switches, and access control lists (ACLs) in **Cisco Packet Tracer** requires constant calculation of subnet boundaries. Manually performing bitwise AND operations, converting masks to binary to find host bits, and calculating exact usable ranges is slow, tedious, and prone to mistakes during lab sessions or CCNA exams.
* **The Solution:** This utility automates the entire subnetting lifecycle. By entering a host IP and a Subnet Mask (or a prefix such as `/24`), the script instantly evaluates the binary structure, isolates the true network address, maps usable host ranges, and logs the results.


<div align="center">
  
## 🛠️ Key Features & Capabilities

</div>

The application processes raw network data dynamically to output complete diagnostics:
* **Binary Conversion:** Converts standard IPv4 dot-decimal inputs into structured, 8-bit padded binary streams.
* **Flexible Mask Input:** Accepts `255.255.255.0`, `/24`, `24`, or everything in one line: `192.168.1.10/24`.
* **Input Validation:** Rejects impossible addresses and masks (for example `999.1.1.1` or `255.0.255.0`) and explains what is wrong.
* **Automated Host Calculation:** Analyzes subnet mask zeros to compute the total number of addresses (`2^n`) and usable hosts (`2^n - 2`; for `/31` and `/32` every address is usable).
* **Bitwise AND Logic Matrix:** Performs exact logical multiplication on binary streams to determine the base Network Address.
* **Boundary Mapping:** Instantly calculates the **First Usable IP**, **Last Usable IP**, and the **Broadcast Address** for any mask from `/0` to `/32`.
* **Wildcard Mask:** Shows the inverted mask used in Cisco ACL and OSPF commands.
* **VLSM Planning:** Type `vlsm` to split a network into subnets of different sizes. The largest subnets are placed first, so no addresses are lost between them.
* **Cisco IOS Commands:** Generates ready-to-paste commands for the routers (interfaces, VLAN subinterfaces, DHCP, OSPF) and switches (VLANs, trunk and access ports) of a VLSM plan.
* **Persistent History Logging:** Automatically appends every calculation with its date and time to an `outputdata.txt` file next to `main.py` for easy copying into Cisco IOS device configuration notes.


<div align="center">
  
## 📂 Code Architecture

</div>

The project follows a clean, modular design separating the core engine, presentation layer, and file I/O operations to maintain the *Single Responsibility Principle*:

```text
IP-Conversion/
├── .gitignore
├── LICENSE
├── README.md
├── banner.png
├── main.py
├── App/
│   ├── __init__.py
│   ├── calculator.py
│   ├── ios.py
│   ├── logger.py
│   ├── ui.py
│   └── vlsm.py
├── tests/
│   ├── __init__.py
│   ├── test_calculator.py
│   ├── test_ios.py
│   ├── test_main.py
│   └── test_vlsm.py
└── .github/workflows/
    └── tests.yml
```


<div align="center">
  
## 🚀 How to Run Locally

</div>

Requires Python 3.10 or newer. No other packages are needed.

1. Clone the repository:
   ```bash
   git clone https://github.com/Hades-db/IP-Conversion
   ```
2. Navigate to the project directory:
   ```bash
   cd IP-Conversion
   ```
3. Run the application:
   ```bash
   python main.py
   ```
4. Type `exit` or press Ctrl+C to quit.
5. Access your dynamic network log history inside: `outputdata.txt`

To run the tests:
```bash
python -m unittest
```


<div align="center">
  
## 🧩 VLSM Example

</div>

Type `vlsm`, enter the network, then add the subnets one per line or separated by commas. An empty line shows the plan:

```text
$:-Enter IP-Address (192.168.1.10 or 192.168.1.10/24) or 'vlsm' ==> vlsm
$:-Enter network to split (192.168.1.0/24) ==> 192.168.1.0/24
Enter a name and the number of hosts, count the router's IP too. Empty line = calculate.
$:-Subnet 1 (example: Sales 50) ==> IT 20
$:-Subnet 2 (example: Sales 50) ==> Sales 50, R1-R2 2
$:-Subnet 4 (example: Sales 50) ==> 

---->VLSM plan for 192.168.1.0/24:

Subnet  Needed  Usable  Network          Mask             First IP      Last IP       Broadcast
--------------------------------------------------------------------------------------------------
Sales   50      62      192.168.1.0/26   255.255.255.192  192.168.1.1   192.168.1.62  192.168.1.63
IT      20      30      192.168.1.64/27  255.255.255.224  192.168.1.65  192.168.1.94  192.168.1.95
R1-R2   2       2       192.168.1.96/30  255.255.255.252  192.168.1.97  192.168.1.98  192.168.1.99

Used addresses: 100 of 256
Free addresses: 156 (192.168.1.100 - 192.168.1.255)
```

* The number of hosts must include every address that a device will use, the router interface as well.
* The smallest subnet is a `/30`, the usual size for a link between two routers.
* A subnet that does not fit is refused at once, and the subnets entered before it are kept.


<div align="center">
  
## ⌨️ Cisco IOS Commands

</div>

After a VLSM plan the program asks for the routers and their interfaces. Press Enter if a router is not connected to a subnet, or at the router name to finish:

```text
$:-Router name (example: R1) ==> R1
$:-R1 interface for Sales 192.168.1.0/26 (g0/0, VLAN 10: g0/0.10, empty = not connected) ==> g0/0
$:-R1 interface for IT 192.168.1.64/27 (g0/0, VLAN 10: g0/0.10, empty = not connected) ==> g0/1
$:-R1 interface for R1-R2 192.168.1.96/30 (g0/0, VLAN 10: g0/0.10, empty = not connected) ==> s0/0/0
$:-R1 DHCP for subnets: 1 Sales, 2 IT (example: 1, 2 or all, empty = none) ==> 

---->Cisco IOS commands for R1:

enable
configure terminal
hostname R1
interface GigabitEthernet0/0
 description Sales
 ip address 192.168.1.1 255.255.255.192
 no shutdown
 exit
interface GigabitEthernet0/1
 description IT
 ip address 192.168.1.65 255.255.255.224
 no shutdown
 exit
interface Serial0/0/0
 description R1-R2
 ip address 192.168.1.97 255.255.255.252
 no shutdown
 exit
router ospf 1
 network 192.168.1.0 0.0.0.63 area 0
 network 192.168.1.64 0.0.0.31 area 0
 network 192.168.1.96 0.0.0.3 area 0
end
```

* The first router in a subnet gets the first usable IP, the next router gets the second one. Enter R1 and R2 one after another, and both ends of the link get their own addresses.
* On a new router, answer `no` to the initial configuration dialog, press Enter to get the `Router>` prompt and paste the commands there.
* If the lab does not use OSPF, do not paste the lines from `router ospf 1` to the last `network`.
* If a serial link stays down, set `clock rate 64000` on the interface with the DCE end of the cable.
* Subnet names go to `description` only if they are in Latin letters, because the IOS console does not take other alphabets.

### VLANs on one router port (router-on-a-stick)

Enter a subinterface such as `g0/0.10`: the number after the dot is the VLAN number. For `g0/0.10` and `g0/0.20` the program writes:

```text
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
```

### DHCP

Answer the DHCP question with subnet numbers or `all`, and the router gives out addresses in these subnets:

```text
$:-R1 DHCP for subnets: 1 Sales, 2 IT (example: 1, 2 or all, empty = none) ==> all
$:-DNS server for DHCP (example: 8.8.8.8, empty = none) ==> 8.8.8.8
```

The commands for the router then also have:

```text
ip dhcp excluded-address 192.168.1.1 192.168.1.10
ip dhcp excluded-address 192.168.1.65 192.168.1.74
ip dhcp pool Sales
 network 192.168.1.0 255.255.255.192
 default-router 192.168.1.1
 dns-server 8.8.8.8
 exit
ip dhcp pool IT
 network 192.168.1.64 255.255.255.224
 default-router 192.168.1.65
 dns-server 8.8.8.8
 exit
```

* The first addresses, up to 10, are kept for routers and devices with static addresses. In a tight subnet fewer are kept, so that every planned host still gets an address.
* Only one router gives out addresses in a subnet. Links between routers (`/30`, serial) are not offered.
* On a PC choose DHCP in Desktop → IP Configuration.

### Switch commands

If a router has VLAN subinterfaces, the program then asks for the switches connected to that router port:

```text
Switches connected to R1 GigabitEthernet0/0, VLANs: 10 Sales, 20 IT. Empty switch name = finish.
$:-Switch name (example: S1) ==> S1
$:-S1 trunk ports to the router and other switches (example: g0/1) ==> g0/1
$:-S1 ports for VLAN 10 Sales (example: fa0/1-10, empty = none) ==> fa0/1-10
$:-S1 ports for VLAN 20 IT (example: fa0/1-10, empty = none) ==> fa0/11-20

---->Cisco IOS commands for S1:

enable
configure terminal
hostname S1
vlan 10
 name Sales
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
interface range FastEthernet0/11 - 20
 switchport mode access
 switchport access vlan 20
 exit
end
```

* Ports can be a list with ranges: `fa0/1-10, fa0/15`. A port cannot be used twice on one switch.
* The trunk keeps the default native VLAN 1. If you change it, add `native` to that VLAN on the router: `encapsulation dot1Q 99 native`.
* On a multilayer switch (3560 and similar) enter `switchport trunk encapsulation dot1q` before `switchport mode trunk`.
* VLAN numbers above 1005 usually need `vtp mode transparent` on the switch.


<div align="center">
  
## 📈 Changelog & Version History

</div>

### 🟢 Version 1.6 (Current Stable)
* **Add:** DHCP server commands for the chosen subnets of a router.

### 🟡 Version 1.5
* **Add:** Cisco IOS commands for switches: VLANs, trunk ports and access ports.
* **Fix:** VLAN 1 on a subinterface is marked as `native`, the reserved VLANs 1002-1005 are refused.

### 🟡 Version 1.4
* **Add:** VLAN subinterfaces (`g0/0.10`) with `encapsulation dot1Q` in the Cisco IOS commands.

### 🟡 Version 1.3
* **Add:** Cisco IOS commands for the routers of a VLSM plan: interfaces, addresses and OSPF.

### 🟡 Version 1.2
* **Add:** VLSM calculator (`vlsm` command): splits a network into subnets for a given number of hosts and shows the free space left.

### 🟡 Version 1.1
* **Fix:** Last IP and broadcast address are now correct for masks from `/0` to `/23` (previously `172.16.0.65534` instead of `172.16.255.254`).
* **Fix:** Correct results for `/31` and `/32`.
* **Fix:** Invalid IP addresses and subnet masks are rejected with a clear message.
* **Fix:** The program exits on Ctrl+D and at the end of piped input instead of looping forever.
* **Add:** Prefix input (`/24`, `192.168.1.10/24`), wildcard mask, total address count, `exit` command.
* **Add:** Date and time in the history file.
* **Add:** Automated tests.

### 🟡 Version 1.0
* **Add:** Automated dynamic backup system (Saves all output text analysis to a local text file).
* **Add:** Robust exception handling (Clear visual output showing what caused the runtime error).
* **Fix:** Deep code refactoring (Corrected the appearance, structure, and readability of the code).
* **Fix:** Minor logic bugs fixed.

### 🟡 Version 0.5
* **Add:** Zero-bit analyzer in Subnet Mask binary streams.
* **Add:** Network host pool capacity calculation (`2^n - 2`).
* **Add:** Automated calculations for Network Last IP and Broadcast address destinations.
* **Fix:** Restructured mathematical logic inside core functions.
* **Fix:** Improved visual code console output formatting.

---

This is an independent educational project. It is not affiliated with or endorsed by Cisco Systems, Inc.
