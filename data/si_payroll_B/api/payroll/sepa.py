"""Signature des ordres de virement SEPA."""
from __future__ import annotations

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

# PAY-16 : RSA-PSS 2048 bits, SHA-256. Signature des fichiers de virement.
def signer_ordre(cle_pem: bytes, donnees: bytes) -> bytes:
    cle = serialization.load_pem_private_key(cle_pem, password=None)
    return cle.sign(
        donnees,
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
        hashes.SHA256(),
    )
