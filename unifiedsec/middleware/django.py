"""
Django WSGI/ASGI Hybrid Secure-by-Default Middleware.
"""
from typing import Any

from .headers import SecurityHeaderPolicy, is_host_allowed, normalize_allowed_hosts

def _import_asgiref():
    try:
        from asgiref.sync import iscoroutinefunction, markcoroutinefunction
        return iscoroutinefunction, markcoroutinefunction
    except ImportError:
        raise ImportError("asgiref is required for Django middleware. Install with 'pip install unifiedsec[middleware]'")


class SecureDefaultDjangoMiddleware:
    """
    Hardened Django Middleware protecting against Host Header Smuggling and 
    injecting zero-lag pre-computed security headers.
    Supports both async and sync execution modes to prevent threadpool starvation.
    """
    sync_capable = True
    async_capable = True

    def __init__(self, get_response: Any):
        self.get_response = get_response
        iscoroutinefunction, markcoroutinefunction = _import_asgiref()
        self.allowed_hosts = normalize_allowed_hosts(_get_allowed_hosts_from_settings())
        self.security_headers = SecurityHeaderPolicy().as_dict()
        
        if iscoroutinefunction(self.get_response):
            markcoroutinefunction(self)

    def __call__(self, request: Any):
        iscoroutinefunction, _ = _import_asgiref()

        request.unifiedsec_raw_path = getattr(request, "path_info", "")
        if not self._request_host_allowed(request):
            return _bad_request_response()
        
        if iscoroutinefunction(self.get_response):
            return self.__acall__(request)
        
        response = self.get_response(request)
        return self._inject_headers(response)

    async def __acall__(self, request: Any):
        request.unifiedsec_raw_path = getattr(request, "path_info", "")
        if not self._request_host_allowed(request):
            return _bad_request_response()

        response = await self.get_response(request)
        return self._inject_headers(response)

    def _inject_headers(self, response: Any):
        for key, value in self.security_headers.items():
            response[key] = value
        return response

    def _request_host_allowed(self, request: Any) -> bool:
        meta = getattr(request, "META", {})
        return is_host_allowed(meta.get("HTTP_HOST"), self.allowed_hosts)


def _get_allowed_hosts_from_settings():
    try:
        from django.conf import settings
    except ImportError:
        return ()

    configured = getattr(settings, "UNIFIEDSEC_ALLOWED_HOSTS", None)
    if configured is not None:
        return configured
    return getattr(settings, "ALLOWED_HOSTS", ())


def _bad_request_response():
    try:
        from django.http import HttpResponseBadRequest
    except ImportError as exc:
        raise ImportError("Django is required. Install with 'pip install unifiedsec[middleware]'") from exc

    return HttpResponseBadRequest("Invalid host header")
