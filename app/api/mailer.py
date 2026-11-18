"""Send the sign-up verification code by email.

Two ways, both free:
- SMTP (standard library): Gmail with an app password (smtp.gmail.com:587, ~500 mails/day) or Brevo's relay.
- Brevo's HTTPS API (BREVO_API_KEY, 300/day): for hosts that block outgoing mail ports, as many free hosts do.
"""

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr

from app.core.config import get_settings
from app.core.logging import get_logger
from app.tools.common import request_json

log = get_logger(__name__)


BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def _use_brevo_api() -> bool:
    s = get_settings()
    return bool(s.brevo_api_key and s.mail_from)


def mail_configured() -> bool:
    s = get_settings()
    return _use_brevo_api() or bool(s.smtp_host and s.smtp_user and s.smtp_password)


def code_message(to: str, code: str, minutes: int) -> EmailMessage:
    s = get_settings()
    msg = EmailMessage()
    msg["From"] = s.mail_from or s.smtp_user or ""
    msg["To"] = to
    msg["Subject"] = f"{code} is your PlacementPilot code"
    msg.set_content(
        f"Your PlacementPilot verification code is {code}.\n\n"
        f"It works for {minutes} minutes. If you did not create an account, ignore this email.\n")
    return msg


def send_code(to: str, code: str, minutes: int) -> str | None:
    """Send the code. Returns None on success, or a short reason the caller can show."""
    s = get_settings()
    if not mail_configured():
        return "Email sending is not set up on this server."
    if _use_brevo_api():
        return _send_brevo(code_message(to, code, minutes))
    context = ssl.create_default_context()
    try:
        if s.smtp_port == 465:
            server = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=15, context=context)
        else:
            server = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15)
            server.starttls(context=context)
        with server:
            server.login(s.smtp_user, s.smtp_password)
            server.send_message(code_message(to, code, minutes))
        return None
    except (smtplib.SMTPException, OSError) as exc:
        log.error("Could not send the verification email: %s", type(exc).__name__)  # never log the code
        return "We could not send the email just now. Try again in a minute."


def _send_brevo(msg: EmailMessage) -> str | None:
    s = get_settings()
    name, sender = parseaddr(msg["From"])
    body = {"sender": {"email": sender, **({"name": name} if name else {})}, "to": [{"email": msg["To"]}],
            "subject": msg["Subject"], "textContent": msg.get_content()}
    try:
        request_json("POST", BREVO_URL, json=body, headers={"api-key": s.brevo_api_key, "accept": "application/json"})
        return None
    except Exception as exc:  # noqa: BLE001 - any failure becomes a message; the sign-up itself must not crash
        log.error("Brevo API send failed: %s", type(exc).__name__)
        return "We could not send the email just now. Try again in a minute."
