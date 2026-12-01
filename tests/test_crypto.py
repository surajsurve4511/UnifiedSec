import pytest

pytest.importorskip("cryptography")
pytest.importorskip("nacl")

from unifiedsec.crypto.encryption import SymmetricEncryption, hash_password, verify_password

def test_symmetric_encryption():
    data = b"confidential payload"
    crypto = SymmetricEncryption()
    
    token = crypto.encrypt(data)
    assert token != data
    
    decrypted = crypto.decrypt(token)
    assert decrypted == data

def test_password_hashing():
    password = "SuperSecretPassword123!"
    hashed = hash_password(password)
    
    assert hashed != password.encode()
    assert verify_password(hashed, password) is True
    assert verify_password(hashed, "WrongPassword") is False
