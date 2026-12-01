"""
Wrapper for the cryptography library's recipes layer, providing 
secure-by-default symmetric encryption and password hashing.
"""
from typing import Optional

def _import_fernet():
    try:
        from cryptography.fernet import Fernet
        return Fernet
    except ImportError:
        raise ImportError("cryptography is required. Install with 'pip install unifiedsec[crypto]'")

def _import_argon2():
    try:
        import nacl.pwhash
        import nacl.exceptions
        algorithm = getattr(nacl.pwhash, "argon2id", nacl.pwhash.argon2i)
        return algorithm, nacl.exceptions
    except ImportError:
        raise ImportError("PyNaCl is required. Install with 'pip install unifiedsec[crypto]'")


class SymmetricEncryption:
    """
    High-level interface for AES-128-CBC + HMAC-SHA256 via Fernet recipes.
    """
    def __init__(self, key: Optional[bytes] = None):
        Fernet = _import_fernet()
        self.key = key or Fernet.generate_key()
        self._fernet = Fernet(self.key)

    @classmethod
    def generate_key(cls) -> bytes:
        Fernet = _import_fernet()
        return Fernet.generate_key()

    def encrypt(self, data: bytes) -> bytes:
        return self._fernet.encrypt(data)

    def decrypt(self, token: bytes) -> bytes:
        return self._fernet.decrypt(token)


def hash_password(password: str) -> bytes:
    """
    Securely hash a password using Argon2id (via PyNaCl).
    """
    algorithm, _ = _import_argon2()
    password_bytes = password.encode('utf-8')
    return algorithm.str(password_bytes)

def verify_password(hashed: bytes, password: str) -> bool:
    """
    Verify a password against a PyNaCl-generated Argon2id hash.
    """
    algorithm, exc = _import_argon2()
    password_bytes = password.encode('utf-8')
    try:
        return algorithm.verify(hashed, password_bytes)
    except exc.InvalidkeyError:
        return False
