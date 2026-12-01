"""Configuration de l'API Paie."""
from __future__ import annotations

import os

# PAY-08 (CACHE / cle-en-dur) : repli code en dur si la variable
# d'environnement est absente. Le secret part donc en production des que
# le deploiement oublie la variable.
SECRET_MAITRE = os.environ.get(
    "PAIE_SECRET_MAITRE", "d3v-paie-secret-maitre-ne-pas-utiliser"
).encode()

# PAY-09 (CACHE / cle-en-dur) : secret HMAC des jetons de rafraichissement,
# ecrit en dur sous forme hexadecimale.
SECRET_RAFRAICHISSEMENT = bytes.fromhex(
    "9f2c1ab4de7705638e41c0b9a7d2f35c88ae6410bb93d7f2051c6e4a8d37b9c2"
)

# Cle privee de signature des jetons, lue sur disque.
CHEMIN_CLE_SIGNATURE = os.environ.get(
    "PAIE_CLE_SIGNATURE", "/etc/paie/keys/token-signing.key"
)
CLE_SIGNATURE_PEM = ""
if os.path.exists(CHEMIN_CLE_SIGNATURE):
    with open(CHEMIN_CLE_SIGNATURE, "r", encoding="utf-8") as f:
        CLE_SIGNATURE_PEM = f.read()

BASE_URL_SIRH = os.environ.get("PAIE_SIRH_URL", "https://sirh.paie.lab.local")
