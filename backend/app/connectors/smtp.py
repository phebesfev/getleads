import smtplib
import socket
import ssl
from email.message import EmailMessage
from email.utils import make_msgid

from app.core.errors import AppError


def _open_ipv4_socket(host: str, port: int, timeout: int = 20) -> socket.socket:
    """Connect over IPv4 to avoid Errno 101 on networks without IPv6 routing."""
    infos = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
    ip = str(infos[0][4][0])
    return socket.create_connection((ip, port), timeout=timeout)


def send_email_smtp(
    *,
    host: str,
    port: int,
    username: str,
    password: str,
    use_tls: bool,
    from_name: str,
    from_email: str,
    to_email: str,
    subject: str,
    body: str,
) -> str:
    """Send a plain-text email over SMTP (supports port 465 SSL and 587 STARTTLS)."""
    if not host or not from_email:
        raise AppError("mailbox_not_configured", "SMTP settings are incomplete", status_code=400)

    domain = from_email.split("@")[-1] if "@" in from_email else "localhost"
    message_id = make_msgid(domain=domain)
    msg = EmailMessage()
    msg["From"] = f"{from_name} <{from_email}>" if from_name else from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg["Message-ID"] = message_id
    msg.set_content(body)

    try:
        context = ssl.create_default_context()
        if port == 465:
            server = smtplib.SMTP_SSL(timeout=20, context=context)
            server.sock = context.wrap_socket(
                _open_ipv4_socket(host, port), server_hostname=host
            )
            server.file = server.sock.makefile("rb")
            server._host = host  # type: ignore[attr-defined]
            code, _ = server.getreply()
            if code != 220:
                server.close()
                raise smtplib.SMTPConnectError(code, "Unexpected SMTP greeting")
            server.ehlo()
        else:
            server_plain = smtplib.SMTP(timeout=20)
            server_plain.sock = _open_ipv4_socket(host, port)
            server_plain.file = server_plain.sock.makefile("rb")
            server_plain._host = host  # type: ignore[attr-defined]
            code, _ = server_plain.getreply()
            if code != 220:
                server_plain.close()
                raise smtplib.SMTPConnectError(code, "Unexpected SMTP greeting")
            server = server_plain  # type: ignore[assignment]
            server.ehlo()
            if use_tls:
                server.starttls(context=context)
                server.ehlo()

        try:
            clean_password = password.replace(" ", "").strip()
            if username and clean_password:
                server.login(username, clean_password)
            server.send_message(msg)
        finally:
            try:
                server.quit()
            except smtplib.SMTPException:
                server.close()
    except (OSError, smtplib.SMTPException) as exc:
        raise AppError("smtp_send_failed", f"SMTP send failed: {exc}", status_code=502) from exc
    return message_id
