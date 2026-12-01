"""
Wrapper for pwntools, exposing the global context manager in a thread-safe
and unified way, preventing un-intended global state side-effects if needed.
"""
from typing import Any

def _import_pwntools():
    try:
        import pwn
        return pwn
    except ImportError:
        raise ImportError("pwntools is required. Install with 'pip install unifiedsec[pwn]'")

def set_context(**kwargs: Any):
    """
    Set pwntools context variables globally. 
    Supported kwargs include: arch, os, endian, bits.
    """
    pwn = _import_pwntools()
    for key, value in kwargs.items():
        if hasattr(pwn.context, key):
            setattr(pwn.context, key, value)
        else:
            raise ValueError(f"Invalid pwntools context attribute: {key}")

def get_context_manager():
    """
    Retrieve the raw pwntools context manager for advanced usage or nested threads.
    """
    pwn = _import_pwntools()
    return pwn.context
