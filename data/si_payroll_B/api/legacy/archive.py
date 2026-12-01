"""Acces aux archives de l'ancien SIRH. Code conserve pour relecture."""
from __future__ import annotations

import hashlib

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

# PAY-17 (CACHE / code-mort) : 3DES-CBC, dechiffrement des archives 2015-2019.
# Fonction plus appelee depuis la refonte, jamais supprimee.
def _dechiffrer_archive_2016(cle24: bytes, iv8: bytes, chiffre: bytes) -> bytes:
    dechiffreur = Cipher(algorithms.TripleDES(cle24), modes.CBC(iv8)).decryptor()
    return dechiffreur.update(chiffre) + dechiffreur.finalize()


# PAY-18 (CACHE / code-mort) : empreintes RIPEMD-160 des anciens exports.
def _empreinte_export_v1(donnees: bytes) -> str:
    return hashlib.new("ripemd160", donnees).hexdigest()
