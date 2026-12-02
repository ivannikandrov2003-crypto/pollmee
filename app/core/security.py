import hashlib
import secrets
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()
_dummy = hasher.hash(secrets.token_urlsafe(32))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def username_key(username: str) -> str:
    return unicodedata.normalize("NFKC", username).casefold().strip()


def password_matches(encoded: str | None, password: str) -> bool:
    try:
        return hasher.verify(encoded or _dummy, password) and encoded is not None
    except (VerificationError, InvalidHashError):
        return False
