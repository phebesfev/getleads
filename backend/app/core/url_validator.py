import ipaddress
import socket
from urllib.parse import urlparse

from app.core.errors import AppError


def validate_public_url(raw_url: str) -> str:
    """Ensure URL is http(s) and does not resolve to a private/local IP."""
    url = raw_url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise AppError("invalid_url", "URL must use http or https", status_code=422)

    hostname = parsed.hostname.lower()
    if hostname in {"localhost", "127.0.0.1", "::1"}:
        raise AppError("invalid_url", "Internal addresses are not allowed", status_code=422)

    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise AppError(
            "invalid_url", f"Could not resolve host: {hostname}", status_code=422
        ) from exc

    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
        ):
            raise AppError("invalid_url", "Internal addresses are not allowed", status_code=422)

    return url