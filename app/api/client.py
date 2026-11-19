"""The visitor's real IP address, for per-address rate limits.

`X-Forwarded-For` is written by whoever sends the request, so trusting it blindly lets an attacker send a
new fake address on every request and never hit a limit. Each proxy *appends* the address it saw, so only
the entries added by our own proxies can be believed:

- Our Cloudflare Worker proves itself with a shared secret header (`PROXY_SECRET`) and puts the visitor's
  address first; then that first entry is used.
- Behind a Cloudflare Tunnel the app has no public port, so every request came through Cloudflare, which
  overwrites `CF-Connecting-IP` with the visitor's address. `CLIENT_IP_HEADER=cf-connecting-ip` uses it.
- Otherwise, with `TRUSTED_PROXY_HOPS = n`, the n-th entry from the right is the one our nearest proxy saw.
- With no trusted proxy (local runs), the TCP peer address is used and the header is ignored.
"""

import hmac
import ipaddress

from fastapi import Request

from app.core.config import get_settings

PROXY_HEADER = "x-pp-proxy"


def _forwarded(request: Request) -> list[str]:
    values = request.headers.getlist("x-forwarded-for")
    return [part.strip() for value in values for part in value.split(",") if part.strip()]


def _valid_ip(text: str) -> str | None:
    try:
        return str(ipaddress.ip_address(text))
    except ValueError:
        return None


def client_ip(request: Request) -> str:
    """The address to rate-limit by. Never taken from a part of the header the visitor could have written."""
    settings = get_settings()
    peer = request.client.host if request.client else "unknown"
    hops = _forwarded(request)
    secret = settings.proxy_secret
    if secret and hops and hmac.compare_digest(request.headers.get(PROXY_HEADER, "").encode(), secret.encode()):
        return _valid_ip(hops[0]) or peer
    if settings.client_ip_header:
        named = _valid_ip(request.headers.get(settings.client_ip_header, "").strip())
        if named:
            return named
    n = settings.trusted_proxy_hops
    if n > 0 and len(hops) >= n:
        return _valid_ip(hops[-n]) or peer
    return peer
