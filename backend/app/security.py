"""Security primitives. These helpers do not create or authenticate user sessions."""
import hashlib
import secrets

from pwdlib import PasswordHash

_password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Hash a password with the recommended Argon2 configuration."""
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters long")
    if len(password) > 1024:
        raise ValueError("Password is too long")
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password without exposing hash-comparison details."""
    try:
        return _password_hash.verify(password, password_hash)
    except (ValueError, TypeError):
        return False


def create_session_token() -> str:
    """Create a high-entropy opaque token; store only its digest in the database."""
    return secrets.token_urlsafe(32)


def digest_session_token(token: str) -> str:
    """Return a SHA-256 digest suitable for indexed session-token lookup."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
