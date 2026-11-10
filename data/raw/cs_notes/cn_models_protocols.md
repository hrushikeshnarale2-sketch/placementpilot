---
doc_type: cs_notes
subject: cn
topic_tags: [cn, osi model, tcp/ip, ip addressing, routing]
source_url: https://book.systemsapproach.org/
contributor: 'PlacementPilot (original summary; further reading "Computer Networks: A Systems Approach", CC BY)'
---

# Computer networks: models, TCP/UDP, IP and routing

## Layered models
- Q: Explain the OSI model. A: Seven layers: Physical (bits on the wire), Data Link (frames, MAC addresses, switches), Network (packets, IP, routers), Transport (segments, TCP/UDP, ports), Session (dialogues), Presentation (encoding, encryption, compression) and Application (HTTP, DNS, SMTP).
- Q: OSI vs TCP/IP model? A: TCP/IP has four layers: Link, Internet, Transport and Application. It merges OSI's top three layers into Application and the bottom two into Link. TCP/IP is what the internet actually uses; OSI is a teaching reference.
- Q: Which devices work at which layer? A: Hub and repeater: Physical. Switch and bridge: Data Link. Router: Network. Gateways and firewalls can work up to Application.
- Q: Hub vs switch vs router? A: A hub broadcasts every frame to all ports. A switch learns MAC addresses and forwards frames only to the right port. A router forwards packets between different networks using IP addresses.

## Transport layer
- Q: TCP vs UDP? A: TCP is connection-oriented, reliable (acknowledgements, retransmission), ordered, with flow and congestion control; used for web, email, file transfer. UDP is connectionless, has no delivery guarantees and lower overhead; used for DNS, streaming, gaming and VoIP.
- Q: Explain the TCP three-way handshake. A: Client sends SYN with its initial sequence number; server replies SYN-ACK with its own; client sends ACK. Then data flows. Closing uses FIN/ACK in each direction (four steps).
- Q: What is flow control vs congestion control? A: Flow control stops the sender from overwhelming the receiver (receiver window, sliding window). Congestion control stops the sender from overwhelming the network (slow start, congestion avoidance, fast retransmit).
- Q: What is a port and a socket? A: A port is a 16-bit number identifying a process on a host (HTTP 80, HTTPS 443, SSH 22, DNS 53). A socket is the endpoint IP address + port; a TCP connection is identified by both ends' sockets.
- Q: Explain stop-and-wait vs sliding window. A: Stop-and-wait sends one packet and waits for its ACK. Sliding window lets several unacknowledged packets be in flight; Go-Back-N resends from the lost packet, Selective Repeat resends only the lost one.

## Network layer
- Q: IPv4 vs IPv6? A: IPv4 uses 32-bit addresses (about 4.3 billion), written as dotted decimal. IPv6 uses 128-bit addresses written in hex, has a simpler header, built-in autoconfiguration and no need for NAT.
- Q: What is subnetting and CIDR? A: Splitting a network into smaller networks using a subnet mask. In CIDR notation 192.168.1.0/24 means the first 24 bits are the network part, leaving 256 addresses (254 usable hosts).
- Q: How many hosts in a /26? A: 32 − 26 = 6 host bits → 2^6 = 64 addresses, 62 usable (minus network and broadcast addresses).
- Q: What are private IP ranges? A: 10.0.0.0/8, 172.16.0.0/12 and 192.168.0.0/16. They are not routed on the public internet and are used behind NAT.
- Q: What is NAT? A: Network Address Translation lets many devices with private IPs share one public IP; the router rewrites addresses and ports in outgoing and incoming packets.
- Q: What is ARP? A: Address Resolution Protocol finds the MAC address for a known IP address on the local network by broadcasting a request.
- Q: What is DHCP? A: It automatically gives a device an IP address, subnet mask, default gateway and DNS server (Discover, Offer, Request, Acknowledge).
- Q: What does ICMP do? A: Carries error and diagnostic messages; ping uses echo request/reply and traceroute uses TTL-expired messages.

## Routing
- Q: Distance vector vs link state routing? A: Distance vector (RIP) routers share their routing tables with neighbours and use Bellman-Ford; simple but slow to converge (count-to-infinity). Link state (OSPF) routers flood link information so each builds the full map and runs Dijkstra.
- Q: What is BGP? A: Border Gateway Protocol, the path-vector protocol that routes traffic between autonomous systems (ISPs) on the internet.
- Q: What is TTL in an IP packet? A: Time To Live, a hop counter decremented by each router; at zero the packet is dropped, which prevents packets looping forever.

## Data link layer
- Q: What is a MAC address? A: A 48-bit hardware address assigned to a network interface, used for delivery within a local network.
- Q: What is CSMA/CD vs CSMA/CA? A: CSMA/CD (classic Ethernet) detects collisions and retransmits after a random back-off. CSMA/CA (Wi-Fi) tries to avoid collisions because wireless devices cannot detect them reliably.
- Q: How are errors detected? A: Parity bits, checksums and CRC (cyclic redundancy check); Hamming codes can also correct single-bit errors.
