"""Scellement et horodatage des bulletins de paie."""
from __future__ import annotations

import hashlib
import hmac

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

CHEMIN_CLE_SCEAU = "/etc/paie/keys/payroll-seal.key"


# PAY-20 : Ed25519, scellement unitaire de chaque bulletin.
def sceller(donnees: bytes) -> bytes:
    with open(CHEMIN_CLE_SCEAU, "rb") as f:
        cle = serialization.load_pem_private_key(f.read(), password=None)
    if not isinstance(cle, Ed25519PrivateKey):
        raise TypeError("cle de sceau inattendue")
    return cle.sign(donnees)


# PAY-21 : SHA-256, empreinte du bulletin avant scellement.
def empreinte(donnees: bytes) -> str:
    return hashlib.sha256(donnees).hexdigest()


# PAY-22 : HMAC-MD5 sur l'identifiant de lot, herite de l'interface
# du prestataire d'impression qui ne sait rien faire d'autre.
CLE_IMPRIMEUR = b"lot-imprimeur-2019"


def jeton_imprimeur(identifiant_lot: str) -> str:
    return hmac.new(CLE_IMPRIMEUR, identifiant_lot.encode(), hashlib.md5).hexdigest()


# PAY-23 : profil PAdES-B pour le PDF scelle (declare, non implemente ici).
PROFIL_SIGNATURE_PDF = "PAdES-B-T"
