"""Lightweight DSA-style digital signature implementation for WAC token flows."""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from typing import Tuple


class SignatureError(Exception):
    """Raised when signature operations fail."""


@dataclass(frozen=True)
class DSASignature:
    """Container representing a digital signature."""

    r: int
    s: int

    def to_tuple(self) -> Tuple[int, int]:
        return self.r, self.s


class SimpleDSASigner:
    """Dependency-free Schnorr-style signature scheme for testing."""

    P: int = 2**521 - 1  # large Mersenne prime for the multiplicative group
    Q: int = P - 1
    G: int = 5

    def __init__(self, private_key: int | None = None) -> None:
        if private_key is None:
            private_key = secrets.randbelow(self.Q - 1) + 1
        if not 0 < private_key < self.Q:
            raise SignatureError("Private key must be in range (0, Q)")
        self.private_key = private_key
        self.public_key = pow(self.G, private_key, self.P)

    @staticmethod
    def _hash_components(*components: bytes) -> int:
        digest = hashlib.sha256()
        for component in components:
            digest.update(component)
        return int.from_bytes(digest.digest(), "big")

    @classmethod
    def _int_to_bytes(cls, value: int) -> bytes:
        length = (value.bit_length() + 7) // 8 or 1
        return value.to_bytes(length, "big")

    def sign(self, message: bytes) -> DSASignature:
        k = secrets.randbelow(self.Q - 1) + 1
        r = pow(self.G, k, self.P)
        e = self._hash_components(self._int_to_bytes(r), message) % self.Q
        s = (k + self.private_key * e) % self.Q
        return DSASignature(r=r, s=s)

    @classmethod
    def verify(cls, message: bytes, signature: DSASignature | Tuple[int, int], public_key: int) -> bool:
        if isinstance(signature, tuple):
            try:
                signature = DSASignature(*signature)
            except TypeError:
                return False
        if not isinstance(signature, DSASignature):
            return False
        if not (0 < public_key < cls.P):
            return False
        r, s = signature.r, signature.s
        if not (0 < r < cls.P and 0 < s < cls.Q):
            return False
        e = cls._hash_components(cls._int_to_bytes(r), message) % cls.Q
        left = pow(cls.G, s, cls.P)
        right = (r * pow(public_key, e, cls.P)) % cls.P
        return left == right


__all__ = ["SimpleDSASigner", "DSASignature", "SignatureError"]
