from cryptography.fernet import Fernet
from flask import current_app


def get_fernet() -> Fernet:
    """Get Fernet cipher from app config."""
    key = current_app.config.get("ENCRYPTION_KEY")
    if not key:
        raise RuntimeError("ENCRYPTION_KEY is not configured in app config")
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt_token(plain_token: str) -> str:
    """Encrypt a token for safe storage in DB."""
    if not plain_token:
        return plain_token
    f = get_fernet()
    return f.encrypt(plain_token.encode()).decode()


def decrypt_token(encrypted_token: str) -> str:
    """Decrypt a token from DB for API calls."""
    if not encrypted_token:
        return encrypted_token
    f = get_fernet()
    return f.decrypt(encrypted_token.encode()).decode()