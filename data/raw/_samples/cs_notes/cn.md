---
doc_type: cs_notes
subject: cn
topic_tags: [cn, osi, tcp, http, dns]
source_url: synthetic
---

# CN notes (SYNTHETIC SAMPLE)

## Models
OSI has 7 layers (physical, data link, network, transport, session, presentation, application). TCP/IP has
4 (link, internet, transport, application).

## TCP vs UDP
TCP is connection-oriented, reliable and ordered (three-way handshake, flow and congestion control).
UDP is connectionless and faster, used for DNS, video calls and gaming.

## What happens when you type a URL
DNS resolution, TCP handshake, TLS handshake for HTTPS, HTTP request, server response, browser renders HTML
and fetches CSS/JS/images.

## Addressing
IPv4 is 32-bit, IPv6 is 128-bit. Subnetting splits a network; NAT maps private to public addresses.

## Common interview questions
- Q: What is DNS? A: The system that maps domain names to IP addresses.
- Q: HTTP vs HTTPS? A: HTTPS is HTTP over TLS, so traffic is encrypted.
- Q: What is a MAC address? A: A 48-bit hardware address used in the data link layer.
