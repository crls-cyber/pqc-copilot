"""Jetons de session et jetons de rafraichissement."""
from __future__ import annotations

import hashlib
import hmac
import time

import jwt

from api.core.settings import CLE_SIGNATURE_PEM, SECRET_RAFRAICHISSEMENT

# PAY-04 : JWT signe en ES256 (ECDSA P-256 + SHA-256).
ALGORITHME = "ES256"
DUREE_S = 900


def emettre(sujet: str) -> str:
    charge = {"sub": sujet, "exp": int(time.time()) + DUREE_S}
    return jwt.encode(charge, CLE_SIGNATURE_PEM, algorithm=ALGORITHME)


def valider(jeton: str, cle_publique_pem: str) -> dict:
    return jwt.decode(jeton, cle_publique_pem, algorithms=[ALGORITHME])


# PAY-05 : jeton de rafraichissement scelle par HMAC-SHA512.
def sceller_rafraichissement(identifiant: str) -> str:
    return hmac.new(
        SECRET_RAFRAICHISSEMENT, identifiant.encode(), hashlib.sha512
    ).hexdigest()


# PAY-06 (CACHE / code-mort) : ancienne validation acceptant alg=none.
# Plus referencee nulle part, mais toujours presente dans le depot.
def _valider_v1_desactive(jeton: str) -> dict:
    return jwt.decode(jeton, options={"verify_signature": False}, algorithms=["none"])
