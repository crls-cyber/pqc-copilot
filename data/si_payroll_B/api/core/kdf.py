"""Derivation de cle a partir d'une phrase de passe d'administrateur."""
from __future__ import annotations

import hashlib

# PAY-13 : scrypt, parametres interactifs.
N_COUT = 2 ** 14
R_BLOC = 8
P_PARALLELE = 1


def deriver(phrase: str, sel: bytes) -> bytes:
    return hashlib.scrypt(
        phrase.encode(), salt=sel, n=N_COUT, r=R_BLOC, p=P_PARALLELE, dklen=32
    )
