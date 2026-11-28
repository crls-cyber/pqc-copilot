"""Signature à valeur probante des factures (format PAdES détaché)."""
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

# Profil de signature à valeur probante.
SIGNATURE_PROFILE = "PAdES-B-T"

_SIGNING_KEY = Path(__file__).resolve().parents[1] / "pki" / "facture-signing.key"


def _load_key():
    return serialization.load_pem_private_key(_SIGNING_KEY.read_bytes(), password=None)


def sign_invoice(pdf_bytes: bytes) -> bytes:
    """Produit une signature détachée d'une facture PDF."""
    key = _load_key()
    return key.sign(pdf_bytes, padding.PKCS1v15(), hashes.SHA256())


def digest_invoice(pdf_bytes: bytes) -> bytes:
    """Empreinte de la facture avant signature."""
    h = hashes.Hash(hashes.SHA256())
    h.update(pdf_bytes)
    return h.finalize()
