"""Does the email's domain accept mail? A DNS lookup that catches typos like `asha@gmial.con`.

It cannot tell whether the inbox exists (only the verification code proves that), and it never blocks
sign-up when DNS itself is unreachable: a broken network must not lock students out.
"""

from functools import lru_cache

import dns.exception
import dns.resolver

from app.core.logging import get_logger

log = get_logger(__name__)
TIMEOUT_S = 3.0


def _has_records(domain: str, kind: str) -> bool:
    try:
        return len(dns.resolver.resolve(domain, kind, lifetime=TIMEOUT_S)) > 0
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
        return False


@lru_cache(maxsize=2048)
def domain_accepts_mail(domain: str) -> bool | None:
    """True if the domain can receive mail, False if it certainly cannot, None if DNS could not be asked.

    Mail goes to the MX hosts; with no MX record, mail servers fall back to the A/AAAA address (RFC 5321).
    A "null MX" (`0 .`, RFC 7505) means the domain explicitly accepts no mail.
    """
    try:
        try:
            answers = dns.resolver.resolve(domain, "MX", lifetime=TIMEOUT_S)
            hosts = [str(r.exchange).rstrip(".") for r in answers]
            return any(hosts)  # a null MX has an empty exchange
        except dns.resolver.NoAnswer:
            return _has_records(domain, "A") or _has_records(domain, "AAAA")
        except dns.resolver.NXDOMAIN:
            return False
    except (dns.exception.DNSException, OSError) as exc:  # timeout, no resolver configured, ...
        log.warning("Email domain check skipped for %s: %s", domain, exc)
        return None
