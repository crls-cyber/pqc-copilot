#!/usr/bin/env python3
"""Regenere la PKI et les cles SSH du SI fictif « Paie » (variante B).

Aucun secret n'est versionne : ce script reconstruit localement les cles et
certificats a partir de rien. Les fichiers produits (pki/, ssh/ssh_host_*)
sont ignores par Git. Les empreintes changent a chaque execution, mais
l'inventaire produit reste identique : c'est cette propriete qui compte pour
la reproductibilite des metriques.

Usage :
    cd data/si_payroll_B && uv run python generate_pki.py
"""
from __future__ import annotations

import datetime as dt
import subprocess
import sys
import tempfile
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa
from cryptography.x509.oid import NameOID

ICI = Path(__file__).resolve().parent
PKI = ICI / "pki"
SSH = ICI / "ssh"

SANS_CHIFFREMENT = serialization.NoEncryption()
MAINTENANT = dt.datetime.now(dt.timezone.utc)


def nom(cn: str) -> x509.Name:
    return x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "FR"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Groupe Lab"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "BU Paie"),
        x509.NameAttribute(NameOID.COMMON_NAME, cn),
    ])


def ecrire_cle(chemin: Path, cle) -> None:
    chemin.write_bytes(cle.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=SANS_CHIFFREMENT,
    ))
    chemin.chmod(0o600)


def ecrire_cert(chemin: Path, cert: x509.Certificate) -> None:
    chemin.write_bytes(cert.public_bytes(serialization.Encoding.PEM))


def emettre(sujet_cn, cle_sujet, emetteur_nom, cle_emetteur, jours_debut,
            jours_fin, ca=False, sans=None, hachage=None):
    pub = cle_sujet.public_key()
    b = (x509.CertificateBuilder()
         .subject_name(nom(sujet_cn))
         .issuer_name(emetteur_nom)
         .public_key(pub)
         .serial_number(x509.random_serial_number())
         .not_valid_before(MAINTENANT + dt.timedelta(days=jours_debut))
         .not_valid_after(MAINTENANT + dt.timedelta(days=jours_fin))
         .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True))
    if sans:
        b = b.add_extension(
            x509.SubjectAlternativeName([x509.DNSName(n) for n in sans]),
            critical=False,
        )
    if isinstance(cle_emetteur, ed25519.Ed25519PrivateKey):
        return b.sign(cle_emetteur, None)
    return b.sign(cle_emetteur, hachage or hashes.SHA256())


def cert_signature_faible(cn: str, chemin_cle: Path, chemin_cert: Path) -> str:
    """Certificat auto-signe en SHA-1, impossible via « cryptography » recent.

    Repli sur l'outil openssl en sous-processus. Retourne l'algorithme
    reellement obtenu, pour que la verite terrain reste exacte.
    """
    for algo in ("-sha1", "-sha256"):
        with tempfile.TemporaryDirectory() as tmp:
            essai_cle = Path(tmp) / "k.pem"
            essai_cert = Path(tmp) / "c.pem"
            r = subprocess.run(
                ["openssl", "req", "-x509", "-nodes", algo,
                 "-newkey", "rsa:2048", "-days", "1500",
                 "-keyout", str(essai_cle), "-out", str(essai_cert),
                 "-subj", f"/C=FR/O=Prestataire Impression/CN={cn}"],
                capture_output=True, text=True,
            )
            if r.returncode == 0:
                chemin_cle.write_bytes(essai_cle.read_bytes())
                chemin_cle.chmod(0o600)
                chemin_cert.write_bytes(essai_cert.read_bytes())
                return algo.lstrip("-")
    raise RuntimeError("impossible de generer le certificat du prestataire")


def principal() -> int:
    PKI.mkdir(exist_ok=True)
    SSH.mkdir(exist_ok=True)

    # --- PAY-47 : racine ECDSA P-384, auto-signee, 10 ans ----------------
    cle_racine = ec.generate_private_key(ec.SECP384R1())
    cert_racine = emettre("Groupe Lab Paie Root CA", cle_racine, nom("Groupe Lab Paie Root CA"),
                          cle_racine, -365, 3650, ca=True, hachage=hashes.SHA384())
    ecrire_cle(PKI / "root-ca.key", cle_racine)
    ecrire_cert(PKI / "root-ca.crt", cert_racine)

    # --- PAY-48 : intermediaire RSA-3072, signee par la racine -----------
    cle_inter = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    cert_inter = emettre("Groupe Lab Paie Issuing CA", cle_inter, cert_racine.subject,
                         cle_racine, -200, 1800, ca=True, hachage=hashes.SHA384())
    ecrire_cle(PKI / "issuing-ca.key", cle_inter)
    ecrire_cert(PKI / "issuing-ca.crt", cert_inter)

    # --- PAY-49 : feuille paie.lab.local, ECDSA P-256, valide ------------
    cle_paie = ec.generate_private_key(ec.SECP256R1())
    cert_paie = emettre("paie.lab.local", cle_paie, cert_inter.subject, cle_inter,
                        -30, 335, sans=["paie.lab.local", "www.paie.lab.local"])
    ecrire_cle(PKI / "paie.lab.local.key", cle_paie)
    ecrire_cert(PKI / "paie.lab.local.crt", cert_paie)

    # --- PAY-50 : feuille sirh-legacy, RSA-2048, EXPIREE -----------------
    cle_sirh = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cert_sirh = emettre("sirh-legacy.lab.local", cle_sirh, cert_inter.subject, cle_inter,
                        -800, -45, sans=["sirh-legacy.lab.local"])
    ecrire_cle(PKI / "sirh-legacy.key", cle_sirh)
    ecrire_cert(PKI / "sirh-legacy.crt", cert_sirh)

    # --- PAY-51 : certificat generique *.rh.lab.local, RSA-2048 ----------
    cle_wild = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cert_wild = emettre("*.rh.lab.local", cle_wild, cert_inter.subject, cle_inter,
                        -60, 670, sans=["*.rh.lab.local", "rh.lab.local"])
    ecrire_cle(PKI / "wildcard-rh.key", cle_wild)
    ecrire_cert(PKI / "wildcard-rh.crt", cert_wild)

    # --- PAY-52 : certificat du prestataire, auto-signe, signature faible -
    algo = cert_signature_faible("impression.prestataire.local",
                                 PKI / "prestataire.key", PKI / "prestataire.crt")

    # --- PAY-53 : la cle du sceau des bulletins est REUTILISEE comme cle
    #     du certificat client mTLS vers la DSN. Un seul secret, deux usages.
    cle_sceau = ed25519.Ed25519PrivateKey.generate()
    ecrire_cle(PKI / "payroll-seal.key", cle_sceau)
    cert_dsn = emettre("dsn-client.paie.lab.local", cle_sceau, cert_inter.subject,
                       cle_inter, -15, 350, sans=["dsn-client.paie.lab.local"])
    ecrire_cert(PKI / "dsn-client.crt", cert_dsn)
    (PKI / "dsn-client.key").write_bytes((PKI / "payroll-seal.key").read_bytes())
    (PKI / "dsn-client.key").chmod(0o600)

    # --- PAY-54 : cle de signature des jetons, Ed25519, dans la PKI ------
    cle_jetons = ed25519.Ed25519PrivateKey.generate()
    ecrire_cle(PKI / "token-signing.key", cle_jetons)

    # --- Cles d'hote SSH -------------------------------------------------
    hote_ed = ed25519.Ed25519PrivateKey.generate()
    (SSH / "ssh_host_ed25519_key").write_bytes(hote_ed.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.OpenSSH,
        encryption_algorithm=SANS_CHIFFREMENT,
    ))
    (SSH / "ssh_host_ed25519_key").chmod(0o600)
    (SSH / "ssh_host_ed25519_key.pub").write_bytes(
        hote_ed.public_key().public_bytes(
            encoding=serialization.Encoding.OpenSSH,
            format=serialization.PublicFormat.OpenSSH,
        ) + b" root@paie-gw.lab.local\n"
    )

    hote_rsa = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    (SSH / "ssh_host_rsa_key").write_bytes(hote_rsa.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.OpenSSH,
        encryption_algorithm=SANS_CHIFFREMENT,
    ))
    (SSH / "ssh_host_rsa_key").chmod(0o600)
    (SSH / "ssh_host_rsa_key.pub").write_bytes(
        hote_rsa.public_key().public_bytes(
            encoding=serialization.Encoding.OpenSSH,
            format=serialization.PublicFormat.OpenSSH,
        ) + b" root@paie-gw.lab.local\n"
    )

    print("Generation terminee : pki/ et ssh/ regeneres.")
    print(f"  certificat du prestataire signe en {algo}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
