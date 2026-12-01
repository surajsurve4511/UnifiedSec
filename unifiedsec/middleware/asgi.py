"""
ASGI Secure-by-Default Middleware for FastAPI/Starlette.
"""
from typing import Mapping, Sequence

from .headers import SecurityHeaderPolicy, is_host_allowed, normalize_allowed_hosts

def _import_starlette():
    try:
        from starlette.middleware.base import BaseHTTPMiddleware
        from starlette.responses import PlainTextResponse
        return BaseHTTPMiddleware, PlainTextResponse
    except ImportError:
        raise ImportError("Starlette is required. Install with 'pip install unifiedsec[middleware]'")


def _get_base_middleware():
    BaseHTTPMiddleware, _ = _import_starlette()
    return BaseHTTPMiddleware

try:
    BaseClass = _get_base_middleware()
except ImportError:
    BaseClass = object  # Fallback to prevent import error at module level, will fail on instantiation


class SecureDefaultASGIMiddleware(BaseClass):
    """
    Hardened ASGI Middleware protecting against Host Header Smuggling and 
    injecting zero-lag pre-computed security headers.
    """

    def __init__(
        self,
        app,
        *,
        allowed_hosts: Sequence[str] | None = None,
        header_policy: SecurityHeaderPolicy | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ):
        if BaseClass is object:
            _import_starlette()
        super().__init__(app)
        self.allowed_hosts = normalize_allowed_hosts(allowed_hosts)
        if header_policy is None:
            header_policy = SecurityHeaderPolicy(extra_headers=extra_headers or {})
        self.security_headers = header_policy.as_dict()

    async def dispatch(self, request, call_next):
        _, PlainTextResponse = _import_starlette()

        host = _header_from_scope(request.scope, b"host")
        if not is_host_allowed(host, self.allowed_hosts):
            return PlainTextResponse("Invalid host header", status_code=400)

        # Use raw ASGI un-reconstructed path for security decisions.
        raw_path = request.scope.get("path", "")
        request.scope["unifiedsec.raw_path"] = raw_path

        response = await call_next(request)
        for key, value in self.security_headers.items():
            response.headers[key] = value

        return response


def _header_from_scope(scope: dict, name: bytes) -> str | None:
    for key, value in scope.get("headers", ()):
        if key.lower() == name:
            return value.decode("latin1")
    return None
