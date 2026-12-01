"""Consolidation de l'inventaire et génération du CBOM CycloneDX 1.6.

- `inventorier_si` lance les quatre outils déterministes + la détection de
  clés réutilisées sur un SI et renvoie la liste consolidée des trouvailles.
- `construire_cbom` transforme ces trouvailles en document CycloneDX 1.6
  (généré à la main pour un contrôle total du mapping).
- `valider_schema` vérifie le document contre le schéma officiel 1.6 via
  cyclonedx-python-lib.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from cryptography.hazmat.primitives import serialization

from .modeles import CryptoFinding
from .outils.analyser_x509 import analyser_x509
from .outils.scan_ssh import scan_ssh
from .outils.scan_tls_lab import scan_tls_lab
from .outils.semgrep_crypto import semgrep_crypto


def detecter_cles_reutilisees(pki_dir: str | Path) -> list[CryptoFinding]:
    """Détecte les clés privées partagées entre plusieurs usages (anti-pattern)."""
    pki_dir = Path(pki_dir)
    empreintes: dict[str, list[str]] = {}
    for keyfile in sorted(pki_dir.glob("*.key")):
        try:
            key = serialization.load_pem_private_key(keyfile.read_bytes(), password=None)
            pub = key.public_key().public_bytes(
                serialization.Encoding.DER,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        except (ValueError, Exception):
            continue
        emp = hashlib.sha256(pub).hexdigest()[:16]
        empreintes.setdefault(emp, []).append(keyfile.name)

    findings: list[CryptoFinding] = []
    for emp, fichiers in empreintes.items():
        if len(fichiers) > 1:
            tries = sorted(fichiers)
            # un finding par fichier du groupe : chacun est un actif localisé,
            # appariable à la vérité terrain par son chemin exact.
            for nom in tries:
                findings.append(CryptoFinding(
                    type="related-crypto-material", primitive="clé réutilisée",
                    emplacement=f"{pki_dir}/{nom}",
                    outil="detecter_cles_reutilisees",
                    details={"reutilise_avec": [f for f in tries if f != nom], "empreinte": emp},
                ))
    return findings


def inventorier_si(racine: str | Path) -> list[CryptoFinding]:
    """Inventaire consolidé d'un SI fictif par les quatre outils + réutilisation."""
    r = Path(racine)
    findings: list[CryptoFinding] = []
    findings += analyser_x509(r / "pki")
    findings += scan_ssh(r / "ssh")
    # Répertoires confiés à un outil dédié : ils ne passent pas par l'analyseur
    # de code. Tous les autres sous-répertoires du SI sont analysés, quel que
    # soit leur nom — un SI de paie a un module « paie », pas « factures ».
    DEDIES = {"pki", "ssh", "nginx"}
    # L'ordre historique est conservé en tête pour que la variante A produise
    # exactement la même liste de trouvailles qu'avant cette correction.
    ORDRE = ("api", "factures", "legacy", "backups")
    sous_reps = [d for d in ORDRE if (r / d).is_dir()]
    sous_reps += sorted(
        p.name for p in r.iterdir()
        if p.is_dir()
        and p.name not in DEDIES
        and p.name not in ORDRE
        and not p.name.startswith((".", "__"))
    )
    for sous in sous_reps:
        findings += semgrep_crypto(r / sous)
    if (r / "requirements.txt").exists():
        findings += semgrep_crypto(r / "requirements.txt")
    findings += scan_tls_lab(r / "nginx")
    findings += detecter_cles_reutilisees(r / "pki")
    return findings


def construire_cbom(
    findings: list[CryptoFinding],
    nom_si: str = "SI billing (variante A)",
    serial: str | None = None,
    timestamp: str | None = None,
) -> dict:
    """Construit un document CBOM CycloneDX 1.6 à partir des trouvailles."""
    components = []
    for i, f in enumerate(findings, 1):
        proprietes = [
            {"name": "pqc:emplacement", "value": f.emplacement},
            {"name": "pqc:outil", "value": f.outil},
        ]
        for cle, val in f.details.items():
            proprietes.append({"name": f"pqc:{cle}", "value": str(val)})
        components.append({
            "type": "cryptographic-asset",
            "name": f.primitive,
            "bom-ref": f"crypto-{i:03d}",
            "cryptoProperties": {"assetType": f.type},
            "properties": proprietes,
        })

    metadata: dict = {
        "component": {"type": "application", "name": nom_si, "bom-ref": "si-root"},
    }
    if timestamp:
        metadata["timestamp"] = timestamp

    cbom: dict = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": metadata,
        "components": components,
    }
    if serial:
        cbom["serialNumber"] = serial
    return cbom


def valider_schema(cbom: dict) -> tuple[bool, str | None]:
    """Valide un CBOM contre le schéma officiel CycloneDX 1.6.

    Importe cyclonedx-python-lib à l'appel (dépendance de validation seulement).
    """
    import json

    from cyclonedx.schema import SchemaVersion
    from cyclonedx.validation.json import JsonStrictValidator

    validateur = JsonStrictValidator(SchemaVersion.V1_6)
    erreurs = validateur.validate_str(json.dumps(cbom))
    if erreurs is None:
        return True, None
    return False, str(erreurs)
