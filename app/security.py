"""Şifre işlemleri. Şifre açık metin olarak saklanmaz (NFR-01)."""

import hashlib
import hmac
import os

ITERATIONS = 200_000


def hash_password(password: str) -> str:
    """Şifreyi rastgele bir tuz (salt) ile hash'ler. Sonuç: "tuz$hash"."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Girilen şifre, kayıtlı hash ile eşleşiyor mu?"""
    try:
        salt_hex, digest_hex = stored.split("$")
        salt = bytes.fromhex(salt_hex)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return hmac.compare_digest(digest.hex(), digest_hex)
