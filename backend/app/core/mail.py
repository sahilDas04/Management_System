import logging
import smtplib
import ssl
from email.message import EmailMessage

from .config import get_settings

log = logging.getLogger("sms")


def send(to: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not settings.smtp_host:
        if settings.is_production:
            log.error("Email not sent: SMTP_HOST is not configured")
        else:
            log.warning("Email to %s\n%s\n\n%s", to, subject, body)
        return
    message = EmailMessage()
    message["From"] = settings.smtp_from or settings.smtp_user or ""
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password or "")
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        log.exception("Email could not be sent")
