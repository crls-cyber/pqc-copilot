"""Outil déterministe : inventaire des certificats X.509.

Scanne un fichier ou un répertoire et produit un CryptoFinding par certificat.
Aucune opération n'est déléguée à un modèle : extraction purement factuelle.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import dsa, ec, ed25519, rsa
from cryptography.x509.oid import NameOID

from ..modeles import CryptoFinding

_OUTIL = "analyser_x509"
_CURVES = {"secp256r1": "P-256", "secp384r1": "P-384", "secp521r1": "P-521"}


def _primitive_et_details(pk) -> tuple[str, dict]:
    if isinstance(pk, rsa.RSAPublicKey):
        return f"RSA-{pk.key_size}", {
            "key_size": pk.key_size,
            "public_exponent": pk.public_numbers().e,
        }
    if isinstance(pk, ec.EllipticCurvePublicKey):
        return f"ECDSA {_CURVES.get(pk.curve.name, pk.curve.name)}", {"curve": pk.curve.name}
    if isinstance(pk, ed25519.Ed25519PublicKey):
        return "Ed25519", {}
    if isinstance(pk, dsa.DSAPublicKey):
        return f"DSA-{pk.key_size}", {"key_size": pk.key_size}
    return type(pk).__name__, {}


def _cn(name: x509.Name) -> str:
    attrs = name.get_attributes_for_oid(NameOID.COMMON_NAME)
    return attrs[0].value if attrs else ""


def analyser_certificat(cert: x509.Certificate, emplacement: str) -> CryptoFinding:
    primitive, details = _primitive_et_details(cert.public_key())
    sig = cert.signature_hash_algorithm
    details["signature_algorithm"] = sig.name if sig is not None else "none"
    details["not_before"] = cert.not_valid_before_utc.date().isoformat()
    details["not_after"] = cert.not_valid_after_utc.date().isoformat()
    details["expired"] = cert.not_valid_after_utc < dt.datetime.now(dt.timezone.utc)
    details["self_signed"] = cert.issuer == cert.subject
    details["subject_cn"] = _cn(cert.subject)
    details["issuer_cn"] = _cn(cert.issuer)
    return CryptoFinding(
        type="certificate", primitive=primitive, emplacement=emplacement,
        outil=_OUTIL, details=details,
    )


def analyser_x509(chemin: str | Path) -> list[CryptoFinding]:
    """Inventorie les certificats X.509 d'un fichier ou d'un répertoire."""
    chemin = Path(chemin)
    fichiers = [chemin] if chemin.is_file() else sorted(
        p for p in chemin.rglob("*") if p.is_file()
    )
    findings: list[CryptoFinding] = []
    for f in fichiers:
        try:
            data = f.read_bytes()
        except OSError:
            continue
        if b"BEGIN CERTIFICATE" not in data:
            continue
        try:
            certs = x509.load_pem_x509_certificates(data)
        except ValueError:
            continue
        findings.extend(analyser_certificat(c, str(f)) for c in certs)
    return findings
