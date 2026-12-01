"""Chiffrement des donnees de paie au repos."""
from __future__ import annotations

import os

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

# PAY-10 : ChaCha20-Poly1305, chiffrement authentifie des bulletins.
def chiffrer_bulletin(cle: bytes, clair: bytes, associees: bytes) -> tuple[bytes, bytes]:
    nonce = os.urandom(12)
    aead = ChaCha20Poly1305(cle)
    return nonce, aead.encrypt(nonce, clair, associees)


def dechiffrer_bulletin(cle: bytes, nonce: bytes, chiffre: bytes, associees: bytes) -> bytes:
    return ChaCha20Poly1305(cle).decrypt(nonce, chiffre, associees)


# PAY-11 : AES-128-CBC sans aucun code d'authentification. Chiffrement
# des pieces jointes RH : malleable, pas d'integrite.
def chiffrer_piece_jointe(cle16: bytes, clair: bytes) -> tuple[bytes, bytes]:
    iv = os.urandom(16)
    chiffreur = Cipher(algorithms.AES(cle16), modes.CBC(iv)).encryptor()
    bourrage = 16 - (len(clair) % 16)
    return iv, chiffreur.update(clair + bytes([bourrage]) * bourrage) + chiffreur.finalize()


# PAY-12 : AES-256-CTR pour le flux d'export vers la comptabilite.
def flux_export(cle32: bytes, nonce16: bytes, clair: bytes) -> bytes:
    chiffreur = Cipher(algorithms.AES(cle32), modes.CTR(nonce16)).encryptor()
    return chiffreur.update(clair) + chiffreur.finalize()
