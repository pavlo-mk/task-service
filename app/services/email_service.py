import structlog
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

from app.config import settings

logger = structlog.get_logger()


def send_reset_email(to_email: str, token: str) -> None:
    reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token}"

    message = Mail(
        from_email=settings.SENDGRID_FROM_EMAIL,
        to_emails=to_email,
        subject="Password Reset Request",
        html_content=(
            f"<p>You requested a password reset.</p>"
            f"<p><a href='{reset_url}'>Click here to reset your password</a></p>"
            f"<p>This link expires in 1 hour.</p>"
            f"<p>If you did not request this, ignore this email.</p>"
        ),
    )

    if not settings.SENDGRID_API_KEY:
        logger.warning("SendGrid API key not configured, skipping email", to=to_email)
        return

    try:
        client = SendGridAPIClient(settings.SENDGRID_API_KEY)
        response = client.send(message)
        logger.info(
            "Reset email sent", to=to_email, status_code=response.status_code
        )
    except Exception as e:
        logger.error("Failed to send reset email", to=to_email, error=str(e))
        raise
