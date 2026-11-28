"""Outil déterministe : inventaire SSH (clés d'hôte, sshd_config, clés autorisées).

Produit un CryptoFinding par clé (hôte et autorisée) et par directive
cryptographique de sshd_config. Extraction purement factuelle.
"""
from __future__ import annotations

from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import dsa, ec, ed25519, rsa

from ..modeles import CryptoFinding

_OUTIL = "scan_ssh"
_CURVES = {"secp256r1": "P-256", "secp384r1": "P-384", "secp521r1": "P-521"}


def _nom_primitive(pub) -> tuple[str, dict]:
    if isinstance(pub, rsa.RSAPublicKey):
        return f"RSA-{pub.key_size}", {"key_size": pub.key_size}
    if isinstance(pub, ec.EllipticCurvePublicKey):
        return f"ECDSA {_CURVES.get(pub.curve.name, pub.curve.name)}", {"curve": pub.curve.name}
    if isinstance(pub, ed25519.Ed25519PublicKey):
        return "Ed25519", {}
    if isinstance(pub, dsa.DSAPublicKey):
        return f"DSA-{pub.key_size}", {"key_size": pub.key_size}
    return type(pub).__name__, {}


def _finding_cle_hote(path: Path) -> CryptoFinding | None:
    try:
        key = serialization.load_ssh_private_key(path.read_bytes(), password=None)
    except (ValueError, Exception):
        return None
    primitive, details = _nom_primitive(key.public_key())
    details["usage"] = "cle-hote-ssh"
    return CryptoFinding(
        type="related-crypto-material", primitive=primitive,
        emplacement=str(path), outil=_OUTIL, details=details,
    )


def _findings_authorized_keys(path: Path) -> list[CryptoFinding]:
    findings: list[CryptoFinding] = []
    for i, ligne in enumerate(path.read_text().splitlines(), 1):
        s = ligne.strip()
        if not s or s.startswith("#"):
            continue
        try:
            pub = serialization.load_ssh_public_key(s.encode())
        except (ValueError, Exception):
            continue
        primitive, details = _nom_primitive(pub)
        details["usage"] = "cle-autorisee"
        findings.append(CryptoFinding(
            type="related-crypto-material", primitive=primitive,
            emplacement=f"{path}:{i}", outil=_OUTIL, details=details,
        ))
    return findings


_DIRECTIVES = {"kexalgorithms": "protocol", "ciphers": "algorithm", "macs": "algorithm"}


def _findings_sshd_config(path: Path) -> list[CryptoFinding]:
    findings: list[CryptoFinding] = []
    for i, ligne in enumerate(path.read_text().splitlines(), 1):
        s = ligne.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split(None, 1)
        if len(parts) != 2:
            continue
        directive, valeur = parts[0].lower(), parts[1].strip()
        if directive in _DIRECTIVES:
            premier = valeur.lstrip("+-^").split(",")[0]
            findings.append(CryptoFinding(
                type=_DIRECTIVES[directive], primitive=premier,
                emplacement=f"{path}:{i}", outil=_OUTIL,
                details={"directive": parts[0], "valeur": valeur},
            ))
    return findings


def scan_ssh(chemin: str | Path) -> list[CryptoFinding]:
    """Inventorie le matériel et la configuration SSH d'un répertoire."""
    chemin = Path(chemin)
    findings: list[CryptoFinding] = []

    sshd = chemin / "sshd_config"
    if sshd.is_file():
        findings += _findings_sshd_config(sshd)

    for keyfile in sorted(chemin.glob("ssh_host_*_key")):
        f = _finding_cle_hote(keyfile)
        if f is not None:
            findings.append(f)

    candidats = [chemin / "authorized_keys"]
    akd = chemin / "authorized_keys.d"
    if akd.is_dir():
        candidats += sorted(p for p in akd.iterdir() if p.is_file())
    for ak in candidats:
        if ak.is_file():
            findings += _findings_authorized_keys(ak)

    return findings
