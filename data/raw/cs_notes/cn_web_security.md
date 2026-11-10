---
doc_type: cs_notes
subject: cn
topic_tags: [cn, http, dns, web, security]
source_url: https://developer.mozilla.org/en-US/docs/Web/HTTP
contributor: 'PlacementPilot (original summary; further reading MDN Web Docs, CC BY-SA)'
---

# Computer networks: the web, DNS, HTTP and security basics

## What happens when you type a URL
- Q: What happens when you type www.example.com in the browser? A: The browser checks its caches, then resolves the domain to an IP via DNS. It opens a TCP connection (three-way handshake) to port 443, does a TLS handshake, then sends an HTTP GET request. The server (often via a load balancer) returns an HTTP response; the browser parses the HTML, fetches CSS, JS and images, builds the DOM and renders the page.

## DNS
- Q: How does DNS resolution work? A: The resolver checks caches; if missing, it asks a root server, which points to the TLD server (.com), which points to the domain's authoritative server, which returns the IP. Results are cached for their TTL.
- Q: Name common DNS record types. A: A (IPv4 address), AAAA (IPv6), CNAME (alias to another name), MX (mail server), NS (name server), TXT (verification, SPF).
- Q: Does DNS use TCP or UDP? A: Mostly UDP on port 53 for speed; TCP for large responses and zone transfers.

## HTTP
- Q: Name the HTTP methods. A: GET (read), POST (create / submit), PUT (replace), PATCH (partial update), DELETE (remove), HEAD (headers only), OPTIONS (allowed methods, used in CORS preflight).
- Q: GET vs POST? A: GET sends parameters in the URL, is cacheable, bookmarkable and should not change data. POST sends data in the body, is not cached and is used for actions that change state.
- Q: What does idempotent mean? A: Repeating the request has the same effect as doing it once. GET, PUT and DELETE are idempotent; POST is not.
- Q: Explain the HTTP status code classes. A: 1xx informational, 2xx success (200 OK, 201 Created, 204 No Content), 3xx redirect (301 permanent, 302 temporary, 304 Not Modified), 4xx client error (400, 401 Unauthorized, 403 Forbidden, 404 Not Found, 429 Too Many Requests), 5xx server error (500, 502 Bad Gateway, 503 Unavailable).
- Q: HTTP vs HTTPS? A: HTTPS is HTTP over TLS: traffic is encrypted, the server's identity is verified with a certificate, and tampering is detected. It uses port 443.
- Q: HTTP/1.1 vs HTTP/2 vs HTTP/3? A: HTTP/1.1 added persistent connections. HTTP/2 multiplexes many requests over one connection with binary framing and header compression. HTTP/3 runs over QUIC (UDP) to avoid TCP head-of-line blocking.
- Q: Why is HTTP stateless and how is state kept? A: Each request is independent. State is kept with cookies, server-side sessions or tokens such as JWTs.
- Q: Cookies vs sessions vs local storage? A: Cookies are small data sent with every request. A session stores data on the server and keeps only an id in a cookie. Local storage keeps data in the browser and is not sent automatically.

## APIs and architecture
- Q: What is REST? A: An architectural style using resources identified by URLs, standard HTTP methods, stateless requests and representations such as JSON.
- Q: REST vs SOAP vs GraphQL? A: SOAP is a strict XML protocol with formal contracts. REST is lighter and resource-based. GraphQL lets the client ask for exactly the fields it needs from one endpoint.
- Q: What is a WebSocket? A: A protocol that upgrades an HTTP connection to a persistent two-way channel, used for chat, live updates and games.
- Q: What is CORS? A: Cross-Origin Resource Sharing, a browser rule that blocks scripts from reading responses from another origin unless the server allows it with Access-Control-Allow-Origin headers.
- Q: What is a CDN? A: A content delivery network of servers around the world that cache static content close to users, reducing latency and load on the origin server.
- Q: What is a load balancer? A: It spreads incoming requests across several servers (round robin, least connections, hashing) and removes unhealthy servers, improving availability and scale.
- Q: Forward proxy vs reverse proxy? A: A forward proxy acts for clients (e.g. a college proxy). A reverse proxy sits in front of servers (e.g. Nginx) for load balancing, caching and TLS termination.

## Security basics
- Q: Symmetric vs asymmetric encryption? A: Symmetric uses one shared key (AES), fast. Asymmetric uses a public/private key pair (RSA, ECC), slower but solves key exchange. TLS uses asymmetric crypto to agree on a symmetric session key.
- Q: Hashing vs encryption? A: Hashing is one-way (SHA-256), used for integrity and storing passwords with a salt. Encryption is reversible with a key.
- Q: What is a firewall? A: A system that allows or blocks traffic based on rules about addresses, ports and protocols.
- Q: Name common web attacks. A: SQL injection (use parameterised queries), XSS (escape output, Content Security Policy), CSRF (anti-CSRF tokens, SameSite cookies), DDoS (rate limiting, CDNs) and man-in-the-middle (HTTPS everywhere).
- Q: What is a VPN? A: A Virtual Private Network creates an encrypted tunnel between a device and a network, so traffic appears to come from the VPN server.
