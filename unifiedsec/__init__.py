from .core.lazy import LazyLoader

__version__ = "0.1.0"

# Lazy loaded submodules prevent optional dependency bloat at import time.
network = LazyLoader("network", globals(), "unifiedsec.network")
crypto = LazyLoader("crypto", globals(), "unifiedsec.crypto")
pwn = LazyLoader("pwn", globals(), "unifiedsec.pwn")
middleware = LazyLoader("middleware", globals(), "unifiedsec.middleware")
ai = LazyLoader("ai", globals(), "unifiedsec.ai")
knowledge = LazyLoader("knowledge", globals(), "unifiedsec.knowledge")
sast = LazyLoader("sast", globals(), "unifiedsec.sast")
soar = LazyLoader("soar", globals(), "unifiedsec.soar")

__all__ = [
    "network",
    "crypto",
    "pwn",
    "middleware",
    "ai",
    "knowledge",
    "sast",
    "soar",
]
