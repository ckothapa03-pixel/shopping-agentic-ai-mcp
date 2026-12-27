"""SMTP delivery for account security messages."""

import base64
import os
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from pathlib import Path
import re
import smtplib
import ssl

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _clean_smtp_setting(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] in {"'", '"'} and value[-1] == value[0]:
        value = value[1:-1].strip()
    return value


class EmailDeliveryError(RuntimeError):
    """Raised when SMTP is unavailable or not configured."""

    def __init__(
        self,
        message: str,
        *,
        smtp_error_class: str | None = None,
        smtp_error_code: int | None = None,
        smtp_error_message: str | None = None,
    ) -> None:
        super().__init__(message)
        self.smtp_error_class = smtp_error_class
        self.smtp_error_code = smtp_error_code
        self.smtp_error_message = smtp_error_message


def _smtp_settings() -> tuple[str, int, str, str, str, bool]:
    load_dotenv(PROJECT_ROOT / ".env", override=False)

    host = _clean_smtp_setting(os.getenv("SMTP_HOST", ""))
    username = _clean_smtp_setting(os.getenv("SMTP_USERNAME", ""))
    password = _clean_smtp_setting(os.getenv("SMTP_PASSWORD", ""))
    from_email = _clean_smtp_setting(os.getenv("SMTP_FROM_EMAIL", ""))
    if not all((host, username, password, from_email)):
        raise EmailDeliveryError(
            "Email delivery is not configured. Set SMTP_HOST, SMTP_USERNAME, "
            "SMTP_PASSWORD, and SMTP_FROM_EMAIL in the project .env file."
        )

    try:
        port = int(_clean_smtp_setting(os.getenv("SMTP_PORT", "587")))
    except ValueError as error:
        raise EmailDeliveryError("SMTP_PORT must be a valid port number.") from error
    if not 1 <= port <= 65535:
        raise EmailDeliveryError("SMTP_PORT must be between 1 and 65535.")

    use_tls_value = _clean_smtp_setting(
        os.getenv("SMTP_USE_TLS", "true")
    ).casefold()
    if use_tls_value not in {"true", "false", "1", "0", "yes", "no", "on", "off"}:
        raise EmailDeliveryError("SMTP_USE_TLS must be true or false.")
    use_tls = use_tls_value in {"true", "1", "yes", "on"}
    if port != 465 and not use_tls:
        raise EmailDeliveryError("SMTP requires TLS.")
    return host, port, username, password, from_email, use_tls


def validate_smtp_configuration() -> None:
    """Ensure SMTP settings exist before an email address is looked up."""
    _smtp_settings()


def _safe_error_details(
    error: OSError | smtplib.SMTPException,
    username: str,
    password: str,
) -> tuple[str, int | None, str]:
    smtp_message = getattr(error, "smtp_error", None)
    if isinstance(smtp_message, bytes):
        message = smtp_message.decode("utf-8", errors="replace")
    elif smtp_message is not None:
        message = str(smtp_message)
    else:
        message = str(error)

    encoded_password = base64.b64encode(password.encode("utf-8")).decode("ascii")
    encoded_plain_auth = base64.b64encode(
        f"\x00{username}\x00{password}".encode("utf-8")
    ).decode("ascii")
    for secret in (
        password,
        repr(password),
        encoded_password,
        encoded_plain_auth,
    ):
        if secret:
            message = message.replace(secret, "[redacted]")
    message = re.sub(r"[\r\n\t]+", " ", message).strip()[:500]
    return (
        type(error).__name__,
        getattr(error, "smtp_code", None),
        message or "No SMTP error message was provided.",
    )


def send_password_reset_otp(email: str, otp: str) -> None:
    send_account_otp(email, otp, "reset")


def send_account_otp(email: str, otp: str, purpose: str) -> None:
    action = {"reset": "reset your Shopwise password", "verify": "verify your Shopwise email",
              "login": "sign in to Shopwise"}[purpose]
    host, port, username, password, from_email, use_tls = _smtp_settings()
    display_name, sender_address = parseaddr(from_email)
    if not sender_address or sender_address.count("@") != 1:
        raise EmailDeliveryError("SMTP_FROM_EMAIL must be a valid email address.")
    try:
        sender_address = Address(addr_spec=sender_address).addr_spec
    except ValueError as error:
        raise EmailDeliveryError(
            "SMTP_FROM_EMAIL must be a valid email address."
        ) from error

    message = EmailMessage()
    message["Subject"] = {"reset": "Your Shopwise password reset code", "verify": "Your Shopwise email verification code", "login": "Your Shopwise sign-in code"}[purpose]
    message["From"] = formataddr((display_name, sender_address))
    message["To"] = email
    message.set_content(
        f"Use this 6-digit code to {action}:\n\n"
        f"{otp}\n\n"
         "This code expires in 10 minutes. If you did not request this code, "
        "you can ignore this email."
    )

    try:
        if port == 465:
            smtp_connection = smtplib.SMTP_SSL(
                host,
                port,
                timeout=30,
                context=ssl.create_default_context(),
            )
        else:
            smtp_connection = smtplib.SMTP(host, port, timeout=30)

        with smtp_connection as smtp:
            smtp.ehlo()
            if use_tls and port != 465:
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
            smtp.login(username, password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        error_class, error_code, error_message = _safe_error_details(
            error,
            username,
            password,
        )
        raise EmailDeliveryError(
            "The verification email could not be sent. Check SMTP settings and try again.",
            smtp_error_class=error_class,
            smtp_error_code=error_code,
            smtp_error_message=error_message,
        ) from error
