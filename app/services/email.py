
import os
import smtplib
import ssl
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()


def send_password_reset_email(
    recipient_email: str,
    reset_token: str
):
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_email = os.getenv("SMTP_EMAIL")
    smtp_password = os.getenv("SMTP_APP_PASSWORD")

    if not all([
        smtp_host,
        smtp_email,
        smtp_password
    ]):
        raise RuntimeError(
            "Email configuration is incomplete"
        )

    message = EmailMessage()
    message["Subject"] = "Password Reset Request"
    message["From"] = smtp_email
    message["To"] = recipient_email

    message.set_content(
        f"""
Hello,

We received a request to reset your password.

Your password reset token is:

{reset_token}

Use this token with the POST /reset-password endpoint.

The token expires in 15 minutes.

If you did not request this reset, you can ignore this email.

Regards,
Your Application Team
"""
    )

    context = ssl.create_default_context()

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.starttls(context=context)

        server.login(smtp_email, smtp_password)

        server.send_message(message)
