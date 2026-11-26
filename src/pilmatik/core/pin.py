"""PIN hashing: salted scrypt from the standard library; the PIN itself is never stored."""

from __future__ import annotations

import hashlib
import hmac
import os
import re

_PIN_RE = re.compile(r"[0-9]{4,8}")
_SCHEME = "scrypt"
_R = 8
_P = 1
_SALT_BYTES = 16


def gecerli_pin(pin: str) -> bool:
    return _PIN_RE.fullmatch(pin) is not None


def _derive(pin: str, salt: bytes, n: int) -> bytes:
    return hashlib.scrypt(pin.encode(), salt=salt, n=n, r=_R, p=_P, maxmem=128 * n * _R * 2)


def ozet_uret(pin: str, n: int) -> str:
    """Return `scrypt$n$salt_hex$hash_hex` with a fresh random per-install salt."""
    salt = os.urandom(_SALT_BYTES)
    return f"{_SCHEME}${n}${salt.hex()}${_derive(pin, salt, n).hex()}"


def pin_dogru(pin: str, ozet: str) -> bool:
    try:
        scheme, n_text, salt_hex, hash_hex = ozet.split("$")
        if scheme != _SCHEME:
            return False
        expected = bytes.fromhex(hash_hex)
        actual = _derive(pin, bytes.fromhex(salt_hex), int(n_text))
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)
