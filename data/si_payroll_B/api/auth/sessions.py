"""Derivation des cles de session a partir du secret maitre."""
from __future__ import annotations

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from api.core.settings import SECRET_MAITRE

# PAY-07 : HKDF-SHA256, derivation d'une cle de session par agent.
INFO_SESSION = b"paie-session-v2"


def deriver_cle_session(identifiant: str) -> bytes:
    kdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=INFO_SESSION + identifiant.encode(),
    )
    return kdf.derive(SECRET_MAITRE)
