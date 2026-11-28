"""Outil déterministe : inventaire des configurations TLS (nginx).

Analyse statique des directives TLS (ssl_protocols, ssl_ciphers, ssl_ecdh_curve,
ssl_dhparam) dans les fichiers de configuration. Aucune connexion réseau :
le « lab » désigne ici le SI fictif analysé hors ligne.
"""
from __future__ import annotations

from pathlib import Path

from ..modeles import CryptoFinding

_OUTIL = "scan_tls_lab"
_VERSIONS = {
    "TLSv1.3": "TLS 1.3", "TLSv1.2": "TLS 1.2",
    "TLSv1.1": "TLS 1.1", "TLSv1": "TLS 1.0",
}


def scan_tls_lab(chemin: str | Path) -> list[CryptoFinding]:
    """Inventorie les actifs TLS des configurations d'un fichier ou répertoire."""
    chemin = Path(chemin)
    fichiers = [chemin] if chemin.is_file() else sorted(chemin.rglob("*.conf"))
    findings: list[CryptoFinding] = []

    for f in fichiers:
        try:
            lignes = f.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for i, ligne in enumerate(lignes, 1):
            s = ligne.strip().rstrip(";").strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split(None, 1)
            if len(parts) != 2:
                continue
            directive, valeur = parts[0].lower(), parts[1].strip()

            if directive == "ssl_protocols":
                for v in valeur.split():
                    if v in _VERSIONS:
                        findings.append(CryptoFinding(
                            type="protocol", primitive=_VERSIONS[v],
                            emplacement=f"{f}:{i}", outil=_OUTIL, details={},
                        ))
            elif directive == "ssl_ciphers":
                premiere = valeur.split(":")[0]
                findings.append(CryptoFinding(
                    type="algorithm", primitive=premiere,
                    emplacement=f"{f}:{i}", outil=_OUTIL,
                    details={"suite_complete": valeur},
                ))
            elif directive == "ssl_ecdh_curve":
                findings.append(CryptoFinding(
                    type="related-crypto-material", primitive=valeur.split(":")[0],
                    emplacement=f"{f}:{i}", outil=_OUTIL, details={},
                ))
            elif directive == "ssl_dhparam":
                findings.append(CryptoFinding(
                    type="related-crypto-material", primitive="DH",
                    emplacement=f"{f}:{i}", outil=_OUTIL, details={"fichier": valeur},
                ))

    # Dédoublonnage par (fichier, type, primitive) : un même protocole déclaré
    # sur deux vhosts distincts reste deux actifs distincts.
    vus: set = set()
    uniques: list[CryptoFinding] = []
    for x in findings:
        fichier = x.emplacement.rsplit(":", 1)[0]
        cle = (fichier, x.type, x.primitive)
        if cle in vus:
            continue
        vus.add(cle)
        uniques.append(x)
    return uniques
