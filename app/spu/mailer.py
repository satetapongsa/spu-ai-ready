"""Send email through SMTP (settings in config: SMTP_*). Plain text plus a simple HTML part, Thai in UTF-8.

Called from a background task after the response, so a slow or broken mail server never delays the page and the
response time does not reveal whether an address has an account. Failures are logged without the link or token.
"""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from html import escape

from . import config

log = logging.getLogger("spu.mail")


def configured() -> bool:
    return bool(config.SMTP_HOST and config.SMTP_FROM)


def mask(email: str) -> str:
    """a***@example.com: enough to read a log line, not enough to collect addresses."""
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}"


def _clean(value: str) -> str:
    # header values never carry line breaks (no header injection through a name or subject)
    return " ".join(str(value).split())


def build(to: str, subject: str, intro: str, button: str, link: str, outro: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = formataddr((config.SMTP_FROM_NAME, config.SMTP_FROM)) if config.SMTP_FROM_NAME else config.SMTP_FROM
    msg["To"] = _clean(to)
    msg["Subject"] = _clean(subject)
    msg["Message-ID"] = make_msgid(domain=(config.SMTP_FROM.partition("@")[2] or None))
    msg.set_content(f"{intro}\n\n{button}:\n{link}\n\n{outro}\n")
    msg.add_alternative(
        '<div style="font-family:Tahoma,Arial,sans-serif;font-size:15px;line-height:1.6;color:#1b1f3b;max-width:520px">'
        f"<p>{escape(intro)}</p>"
        f'<p><a href="{escape(link, quote=True)}" style="display:inline-block;background:#d6336c;color:#fff;'
        f'padding:10px 20px;border-radius:10px;text-decoration:none;font-weight:bold">{escape(button)}</a></p>'
        f'<p style="font-size:13px;color:#666">ถ้าปุ่มกดไม่ได้ คัดลอกลิงก์นี้ไปเปิด:<br>{escape(link)}</p>'
        f'<p style="font-size:13px;color:#666">{escape(outro)}</p></div>',
        subtype="html")
    return msg


def send(msg: EmailMessage, link: str = "") -> bool:
    """True when the SMTP server accepted the message. Never raises."""
    to = str(msg["To"])
    if not configured():
        if config.MAIL_LOG_LINKS:
            log.warning("mail not configured; link for %s: %s", mask(to), link)
        else:
            log.warning("mail not configured (SMTP_HOST, SMTP_FROM): nothing sent to %s", mask(to))
        return False
    try:
        if config.SMTP_SECURITY == "ssl":
            server = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=config.SMTP_TIMEOUT_S,
                                      context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=config.SMTP_TIMEOUT_S)
        with server:
            if config.SMTP_SECURITY == "starttls":
                server.starttls(context=ssl.create_default_context())
            if config.SMTP_USER:
                server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(msg)
        log.info("mail sent to %s: %s", mask(to), msg["Subject"])
        return True
    except (smtplib.SMTPException, OSError) as e:
        log.error("mail to %s failed: %s", mask(to), type(e).__name__)
        return False
