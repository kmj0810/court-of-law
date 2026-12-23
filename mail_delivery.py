"""Send account links through the configured Gmail SMTP account."""

from email.message import EmailMessage
from email.utils import make_msgid
import os
import smtplib
import ssl


class MailDeliveryError(Exception):
    """Mail could not be sent."""


def configured():
    return bool(os.environ.get("LAWCOURT_GMAIL_ADDRESS") and os.environ.get("LAWCOURT_GMAIL_APP_PASSWORD"))


def send_account_link(recipient, subject, body):
    if not configured():
        raise MailDeliveryError("Gmail configuration unavailable")

    sender = os.environ["LAWCOURT_GMAIL_ADDRESS"]
    password = os.environ["LAWCOURT_GMAIL_APP_PASSWORD"]
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message["Message-ID"] = make_msgid(domain="gmail.com")
    message.set_content(body)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10, context=ssl.create_default_context()) as smtp:
            smtp.login(sender, password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        raise MailDeliveryError("Gmail SMTP delivery failed") from None

    return message["Message-ID"]
