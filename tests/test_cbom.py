"""Tests de consolidation d'inventaire et de génération/validation du CBOM."""
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from pqc_copilot.cbom import (
    construire_cbom,
    detecter_cles_reutilisees,
    inventorier_si,
    valider_schema,
)
from pqc_copilot.modeles import CryptoFinding


def _ecrire_cle(dossier: Path, nom: str, cle) -> None:
    pem = cle.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    )
    (dossier / nom).write_bytes(pem)


def test_detecter_cles_reutilisees_signale_doublon(tmp_path):
    cle = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    autre = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    _ecrire_cle(tmp_path, "client-mtls.key", cle)
    _ecrire_cle(tmp_path, "facture-signing.key", cle)  # même clé -> réutilisation
    _ecrire_cle(tmp_path, "server-tls.key", autre)

    findings = detecter_cles_reutilisees(tmp_path)
    # un finding par fichier du couple réutilisé, localisé sur ce fichier
    assert len(findings) == 2
    assert all(f.type == "related-crypto-material" for f in findings)
    assert all(f.primitive == "clé réutilisée" for f in findings)
    empl = sorted(f.emplacement for f in findings)
    assert empl == [f"{tmp_path}/client-mtls.key", f"{tmp_path}/facture-signing.key"]
    # chaque finding référence l'autre clé du couple
    par_fichier = {f.emplacement.split("/")[-1]: f.details["reutilise_avec"] for f in findings}
    assert par_fichier["facture-signing.key"] == ["client-mtls.key"]
    assert par_fichier["client-mtls.key"] == ["facture-signing.key"]


def test_detecter_cles_reutilisees_aucun_doublon(tmp_path):
    _ecrire_cle(tmp_path, "a.key", rsa.generate_private_key(public_exponent=65537, key_size=2048))
    _ecrire_cle(tmp_path, "b.key", rsa.generate_private_key(public_exponent=65537, key_size=2048))
    assert detecter_cles_reutilisees(tmp_path) == []


def test_construire_cbom_structure():
    findings = [
        CryptoFinding(type="algorithm", primitive="RSA-2048", emplacement="api/x.py:1", outil="t"),
        CryptoFinding(type="certificate", primitive="ECDSA P-256", emplacement="pki/s.crt", outil="t"),
        CryptoFinding(type="protocol", primitive="TLS 1.2", emplacement="nginx/t.conf", outil="t"),
        CryptoFinding(type="related-crypto-material", primitive="DH", emplacement="nginx/d.pem", outil="t"),
    ]
    cbom = construire_cbom(findings)
    assert cbom["bomFormat"] == "CycloneDX"
    assert cbom["specVersion"] == "1.6"
    assert cbom["version"] == 1
    assert len(cbom["components"]) == 4
    for comp in cbom["components"]:
        assert comp["type"] == "cryptographic-asset"
        assert comp["cryptoProperties"]["assetType"] in (
            "algorithm", "certificate", "protocol", "related-crypto-material"
        )
        assert comp["bom-ref"]


def test_construire_cbom_mappe_le_type_a_assettype():
    f = CryptoFinding(type="protocol", primitive="TLS 1.3", emplacement="x", outil="t")
    comp = construire_cbom([f])["components"][0]
    assert comp["cryptoProperties"]["assetType"] == "protocol"
    assert comp["name"] == "TLS 1.3"


def test_construire_cbom_reporte_les_details_en_properties():
    f = CryptoFinding(
        type="certificate", primitive="RSA-1024", emplacement="pki/old.crt", outil="analyser_x509",
        details={"expired": True, "key_size": 1024},
    )
    comp = construire_cbom([f])["components"][0]
    noms = {p["name"]: p["value"] for p in comp["properties"]}
    assert noms["pqc:emplacement"] == "pki/old.crt"
    assert noms["pqc:outil"] == "analyser_x509"
    assert noms["pqc:expired"] == "True"
    assert noms["pqc:key_size"] == "1024"


def test_construire_cbom_timestamp_et_serial_optionnels():
    f = CryptoFinding(type="algorithm", primitive="AES-256", emplacement="x", outil="t")
    sans = construire_cbom([f])
    assert "timestamp" not in sans["metadata"]
    assert "serialNumber" not in sans
    avec = construire_cbom([f], serial="urn:uuid:0", timestamp="2026-01-01T00:00:00Z")
    assert avec["metadata"]["timestamp"] == "2026-01-01T00:00:00Z"
    assert avec["serialNumber"] == "urn:uuid:0"


def test_valider_schema_cbom_valide():
    """S'exécute si cyclonedx-python-lib est installé (VM). Ignoré sinon."""
    pytest.importorskip("cyclonedx")
    findings = [
        CryptoFinding(type="algorithm", primitive="RSA-2048", emplacement="api/x.py:1", outil="t"),
        CryptoFinding(type="certificate", primitive="ECDSA P-256", emplacement="pki/s.crt", outil="t"),
        CryptoFinding(type="protocol", primitive="TLS 1.2", emplacement="nginx/t.conf", outil="t"),
        CryptoFinding(type="related-crypto-material", primitive="clé réutilisée", emplacement="pki/", outil="t"),
    ]
    cbom = construire_cbom(findings, serial="urn:uuid:11111111-1111-1111-1111-111111111111")
    valide, erreur = valider_schema(cbom)
    assert valide, f"CBOM invalide : {erreur}"


def test_valider_schema_detecte_un_cbom_invalide():
    pytest.importorskip("cyclonedx")
    cbom = {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
            "components": [{"type": "cryptographic-asset", "name": "X",
                            "cryptoProperties": {"assetType": "valeur-invalide"}}]}
    valide, erreur = valider_schema(cbom)
    assert not valide
    assert erreur


def test_inventorier_si_agrege_les_outils(tmp_path):
    # mini-SI : inventorier_si doit agréger les trouvailles de plusieurs outils
    # et tolérer des répertoires pki/ ssh/ vides.
    for sous in ("pki", "ssh", "nginx", "api"):
        (tmp_path / sous).mkdir()
    (tmp_path / "api" / "x.py").write_text(
        "import bcrypt\nbcrypt.hashpw(b'x', bcrypt.gensalt())\n", encoding="utf-8")
    (tmp_path / "nginx" / "t.conf").write_text("ssl_protocols TLSv1.3;\n", encoding="utf-8")

    findings = inventorier_si(tmp_path)
    outils = {f.outil for f in findings}
    primitives = {f.primitive for f in findings}
    assert "semgrep_crypto" in outils
    assert "scan_tls_lab" in outils
    assert "bcrypt" in primitives
    assert "TLS 1.3" in primitives
