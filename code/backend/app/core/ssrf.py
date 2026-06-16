# app/core/ssrf.py
"""
SSRF protection — validate that an outbound URL does not point at a private,
loopback, link-local, or otherwise reserved network.

Used both when registering external tools (admin_tools) and when actually
executing them (external_tool_connector), so a tool that resolves to an
internal address cannot be reached even if it was registered before DNS
changed (mitigates DNS-rebinding to some degree).
"""
import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeURLError(ValueError):
    """Raised when a URL targets a disallowed (private/internal) address."""


def _is_blocked_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        # Not a literal IP — treat as unknown/unsafe is too aggressive; allow,
        # the resolved-address check below is the real guard.
        return False
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def assert_url_is_safe(url: str) -> None:
    """
    Raise UnsafeURLError if the URL is malformed or resolves to a
    private/internal address. Returns None when the URL is safe.
    """
    if not url:
        raise UnsafeURLError("Empty URL")

    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise UnsafeURLError("URL must use http or https")

    hostname = parsed.hostname
    if not hostname:
        raise UnsafeURLError("URL has no host")

    # Block obvious literal hostnames up front.
    if hostname.lower() in ("localhost", "ip6-localhost"):
        raise UnsafeURLError("Localhost URLs are not permitted")

    # If the host is already a literal IP, check it directly.
    if _is_blocked_ip(hostname):
        raise UnsafeURLError("Private or internal IP addresses are blocked")

    # Resolve the hostname and verify every returned address is public.
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        # DNS failure — let the actual request surface the network error
        # rather than blocking a possibly-valid public host.
        return

    for info in infos:
        ip_str = info[4][0]
        if _is_blocked_ip(ip_str):
            raise UnsafeURLError("Private or internal IP addresses are blocked")
