"""Shared secure-header and host-validation helpers."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Sequence


DEFAULT_CSP = "default-src 'self'"


@dataclass(frozen=True)
class SecurityHeaderPolicy:
    hsts: str = "max-age=31536000; includeSubDomains"
    content_security_policy: str = DEFAULT_CSP
    cache_control: str = "no-store"
    frame_options: str = "DENY"
    referrer_policy: str = "no-referrer"
    extra_headers: Mapping[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, str]:
        headers = {
            "Strict-Transport-Security": self.hsts,
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": self.cache_control,
            "X-Frame-Options": self.frame_options,
            "Content-Security-Policy": self.content_security_policy,
            "Referrer-Policy": self.referrer_policy,
        }
        headers.update(dict(self.extra_headers))
        return headers


def normalize_allowed_hosts(allowed_hosts: Sequence[str] | None) -> tuple[str, ...]:
    if not allowed_hosts:
        return ()
    return tuple(host.strip().lower() for host in allowed_hosts if host and host.strip())


def is_host_allowed(host_header: str | None, allowed_hosts: Sequence[str] | None) -> bool:
    hosts = normalize_allowed_hosts(allowed_hosts)
    if not hosts:
        return True
    if not host_header:
        return False

    host = _strip_port(host_header.split(",", 1)[0].strip().lower())
    for allowed in hosts:
        allowed_host = _strip_port(allowed)
        if allowed_host == "*":
            return True
        if allowed_host.startswith(".") and (host == allowed_host[1:] or host.endswith(allowed_host)):
            return True
        if host == allowed_host:
            return True
    return False


def _strip_port(host: str) -> str:
    if host.startswith("["):
        end = host.find("]")
        return host[: end + 1] if end != -1 else host
    if host.count(":") == 1:
        return host.rsplit(":", 1)[0]
    return host
