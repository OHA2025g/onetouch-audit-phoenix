"""Outbound email adapter — SMTP when configured; never invents delivery success."""
from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from typing import Any, Dict, Optional, Tuple


def smtp_configured() -> bool:
    return bool(os.environ.get("SMTP_HOST", "").strip())


def email_config_status() -> Dict[str, Any]:
    host = os.environ.get("SMTP_HOST", "").strip()
    return {
        "smtp_configured": bool(host),
        "host": host or None,
        "port": int(os.environ.get("SMTP_PORT", "587") or 587),
        "from_addr": os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER") or None,
        "use_tls": str(os.environ.get("SMTP_TLS", "true")).lower() in ("1", "true", "yes", "on"),
        "note": (
            "Set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM and "
            "OTA_FF_INTEGRATIONS_EMAIL_SEND=true to enable live send"
        ),
    }


def send_email(
    to_addr: str,
    subject: str,
    body: str,
    *,
    from_addr: Optional[str] = None,
) -> Tuple[bool, str]:
    """
    Attempt SMTP send. Returns (ok, detail).
    Does not raise on config miss — caller decides queue vs fail.
    """
    cfg = email_config_status()
    if not cfg["smtp_configured"]:
        return False, "SMTP_HOST not set"
    host = cfg["host"]
    port = cfg["port"]
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASSWORD", "").strip()
    sender = from_addr or cfg["from_addr"] or user
    if not sender:
        return False, "SMTP_FROM / SMTP_USER required"
    if not to_addr or "@" not in to_addr:
        return False, "Invalid recipient address"

    msg = EmailMessage()
    msg["Subject"] = subject or "(no subject)"
    msg["From"] = sender
    msg["To"] = to_addr
    msg.set_content(body or "")

    try:
        if cfg["use_tls"]:
            with smtplib.SMTP(host, port, timeout=20) as smtp:
                smtp.ehlo()
                smtp.starttls()
                smtp.ehlo()
                if user:
                    smtp.login(user, password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=20) as smtp:
                if user:
                    smtp.login(user, password)
                smtp.send_message(msg)
        return True, f"sent via {host}:{port}"
    except Exception as e:  # pragma: no cover — network/runtime
        return False, f"SMTP error: {type(e).__name__}: {e}"
