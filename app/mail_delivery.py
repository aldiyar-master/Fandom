"""Отправка реальной ссылки подтверждения через SMTP (без секретов в коде)."""
import os
import ssl
import smtplib
from email.message import EmailMessage
from fastapi import HTTPException


def send_verification(email: str, token: str, invited: bool = False):
    host = os.getenv("SMTP_HOST", "")
    sender = os.getenv("SMTP_FROM") or os.getenv("SMTP_USER")
    if not host or not sender:
        raise HTTPException(503, "Почта ещё не настроена. Заполните SMTP в .env.")
    url = os.getenv("PUBLIC_URL", "http://127.0.0.1:8000").rstrip("/")
    link = f"{url}/verify#token={token}" + ("&invite=1" if invited else "")
    message = EmailMessage()
    message["From"] = sender
    message["To"] = email
    message["Subject"] = "Fandom — подтверждение email"
    message.set_content(
        f"Подтвердите email в Fandom: {link}\n\n"
        "Ссылка действует 30 минут и используется один раз. "
        "Если вы не регистрировались, проигнорируйте письмо."
    )
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
        context = ssl.create_default_context()
        use_ssl = os.getenv("SMTP_SSL", "false").lower() == "true"
        smtp = smtplib.SMTP_SSL(host, port, timeout=12, context=context) if use_ssl else smtplib.SMTP(host, port, timeout=12)
        with smtp:
            if not use_ssl:
                smtp.starttls(context=context)
            if os.getenv("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.getenv("SMTP_PASSWORD", ""))
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException, ValueError):
        raise HTTPException(503, "Не удалось отправить письмо. Проверьте SMTP и повторите позже.") from None
