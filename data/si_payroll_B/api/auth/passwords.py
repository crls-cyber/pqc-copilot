"""Stockage et verification des mots de passe des agents."""
from __future__ import annotations

import hashlib
import os

from argon2 import PasswordHasher

# PAY-01 : Argon2id, parametres OWASP. Schema courant.
_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)


def hacher(mot_de_passe: str) -> str:
    return _hasher.hash(mot_de_passe)


def verifier(empreinte: str, mot_de_passe: str) -> bool:
    try:
        return _hasher.verify(empreinte, mot_de_passe)
    except Exception:
        return False


# PAY-02 : PBKDF2-HMAC-SHA1, 10 000 iterations. Comptes importes de
# l'ancien SIRH, jamais migres. SHA-1 et nombre d'iterations insuffisant.
def verifier_legacy_sirh(empreinte_hex: str, sel: bytes, mot_de_passe: str) -> bool:
    calcule = hashlib.pbkdf2_hmac("sha1", mot_de_passe.encode(), sel, 10000)
    return calcule.hex() == empreinte_hex


# PAY-03 : sel aleatoire par compte, 16 octets, os.urandom.
def nouveau_sel() -> bytes:
    return os.urandom(16)
