"""PBKDF2-SHA256 key hashing for shop X-Shop-Key authentication."""

import hashlib
import hmac
import secrets

_ITERATIONS = 100_000


def hash_key(value: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", value.encode("utf-8"), salt.encode("utf-8"), _ITERATIONS).hex()
    return f"pbkdf2_sha256${_ITERATIONS}${salt}${digest}"


def verify_key(value: str, stored_hash: str) -> bool:
    try:
        scheme, iter_str, salt, expected = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
    except ValueError:
        return False

    actual = hashlib.pbkdf2_hmac("sha256", value.encode("utf-8"), salt.encode("utf-8"), iterations).hex()
    return hmac.compare_digest(actual, expected)


def generate_shop_key() -> str:
    return f"shop_{secrets.token_urlsafe(14)}"
