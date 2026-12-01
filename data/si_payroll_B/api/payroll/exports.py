"""Exports chiffres vers la comptabilite et les organismes sociaux."""
from __future__ import annotations

import os

from cryptography.hazmat.primitives.ciphers.aead import AESCCM
from cryptography.hazmat.primitives.cmac import CMAC
from cryptography.hazmat.primitives.ciphers import algorithms

# PAY-14 : AES-CCM pour les exports DSN (contrainte d'un partenaire).
def chiffrer_dsn(cle: bytes, clair: bytes) -> tuple[bytes, bytes]:
    nonce = os.urandom(13)
    return nonce, AESCCM(cle, tag_length=16).encrypt(nonce, clair, None)


# PAY-15 : CMAC-AES sur les lots d'export, controle d'integrite.
def sceller_lot(cle16: bytes, donnees: bytes) -> bytes:
    c = CMAC(algorithms.AES(cle16))
    c.update(donnees)
    return c.finalize()
