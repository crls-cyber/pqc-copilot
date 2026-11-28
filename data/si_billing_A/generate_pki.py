#!/usr/bin/env python3
"""Génération du matériel cryptographique du SI fictif « Billing » (variante A).

Produit les clés et les certificats que les outils d'inventaire analysent.

Reproductibilité : les CHOIX d'algorithmes sont fixes (inventaire reproductible),
mais les octets des clés varient d'une exécution à l'autre (aléa système). Cela
n'affecte pas les métriques déterministes (rappel/précision, validité du CBOM).

Aucun secret n'est committé : ce script régénère tout dans pki/ et ssh/, que
.gitignore exclut du dépôt. Seule la clé publique DSA héritée (SSH-09) est un
fichier statique, car OpenSSH >= 10 ne sait plus générer de DSA.
"""
from __future__ import annotations

import datetime as dt
import subprocess
import tempfile
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import dh, ec, ed25519, rsa
from cryptography.x509.oid import NameOID

BASE = Path(__file__).resolve().parent
PKI = BASE / "pki"
SSH = BASE / "ssh"


def gen_rsa(bits: int, public_exponent: int = 65537):
    return rsa.generate_private_key(public_exponent=public_exponent, key_size=bits)


def gen_ec(curve):
    return ec.generate_private_key(curve)


def save_private_pem(key, path: Path) -> None:
    path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )


def save_public_pem(key, path: Path) -> None:
    path.write_bytes(
        key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )


def save_cert(cert, path: Path) -> None:
    path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))


def name(cn: str) -> x509.Name:
    return x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "FR"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "GrandGroupe - BU Billing"),
            x509.NameAttribute(NameOID.COMMON_NAME, cn),
        ]
    )


def build_cert(
    subject_name,
    issuer_name,
    subject_pubkey,
    issuer_key,
    *,
    hash_alg,
    days_before: int = 1,
    days_after: int = 365,
    is_ca: bool = False,
    path_length=None,
    san=None,
):
    now = dt.datetime.now(dt.timezone.utc)
    builder = (
        x509.CertificateBuilder()
        .subject_name(subject_name)
        .issuer_name(issuer_name)
        .public_key(subject_pubkey)
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=days_before))
        .not_valid_after(now + dt.timedelta(days=days_after))
        .add_extension(
            x509.BasicConstraints(ca=is_ca, path_length=path_length),
            critical=True,
        )
    )
    if san:
        builder = builder.add_extension(
            x509.SubjectAlternativeName([x509.DNSName(d) for d in san]),
            critical=False,
        )
    # Ed25519 signe sans algorithme de hachage ; les autres prennent hash_alg.
    if isinstance(issuer_key, ed25519.Ed25519PrivateKey):
        return builder.sign(issuer_key, None)
    return builder.sign(issuer_key, hash_alg)


def openssl_selfsigned_sha1(
    key_bits: int, cn: str, out_crt: Path, out_key: Path | None = None, expired: bool = False
) -> None:
    """Certificat auto-signé SHA-1 via l'outil openssl.

    `cryptography` refuse de signer en SHA-1 ; openssl (>= 3.0) l'autorise.
    Si `expired`, tente des dates passées via -not_before/-not_after (openssl
    >= 3.2) et retombe sinon sur -days (certificat valide).
    """
    subj = f"/C=FR/O=GrandGroupe - BU Billing/CN={cn}"
    keypath = out_key if out_key else Path(tempfile.mkstemp(suffix=".key")[1])
    base = [
        "openssl", "req", "-x509", "-newkey", f"rsa:{key_bits}", "-sha1", "-nodes",
        "-keyout", str(keypath), "-out", str(out_crt), "-subj", subj,
    ]
    done = False
    if expired:
        r = subprocess.run(
            base + ["-not_before", "20230101000000Z", "-not_after", "20240101000000Z"],
            capture_output=True,
        )
        done = r.returncode == 0
    if not done:
        r = subprocess.run(base + ["-days", "200"], capture_output=True)
        if r.returncode != 0:
            raise RuntimeError("openssl a échoué : " + r.stderr.decode())
    if out_key is None:
        Path(keypath).unlink(missing_ok=True)


def save_ssh(key, path: Path) -> str:
    path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.OpenSSH,
            serialization.NoEncryption(),
        )
    )
    pub = key.public_key().public_bytes(
        serialization.Encoding.OpenSSH,
        serialization.PublicFormat.OpenSSH,
    )
    Path(str(path) + ".pub").write_bytes(pub + b"\n")
    return pub.decode()


def main() -> None:
    PKI.mkdir(parents=True, exist_ok=True)
    (PKI / "backup").mkdir(parents=True, exist_ok=True)
    SSH.mkdir(parents=True, exist_ok=True)
    (SSH / "authorized_keys.d").mkdir(parents=True, exist_ok=True)

    # CRT-01  CA racine RSA-4096, auto-signée, SHA-256
    root_key = gen_rsa(4096)
    root = build_cert(
        name("Billing Root CA"), name("Billing Root CA"),
        root_key.public_key(), root_key,
        hash_alg=hashes.SHA256(), days_after=365 * 15, is_ca=True, path_length=1,
    )
    save_private_pem(root_key, PKI / "root-ca.key")
    save_cert(root, PKI / "root-ca.crt")

    # CRT-02  CA intermédiaire ECDSA P-384, signée par la racine
    inter_key = gen_ec(ec.SECP384R1())
    inter = build_cert(
        name("Billing Intermediate CA"), root.subject,
        inter_key.public_key(), root_key,
        hash_alg=hashes.SHA256(), days_after=365 * 10, is_ca=True, path_length=0,
    )
    save_private_pem(inter_key, PKI / "intermediate-ca.key")
    save_cert(inter, PKI / "intermediate-ca.crt")

    # CRT-03  serveur TLS ECDSA P-256, signé par l'intermédiaire
    server_key = gen_ec(ec.SECP256R1())
    server = build_cert(
        name("api.billing.example"), inter.subject,
        server_key.public_key(), inter_key,
        hash_alg=hashes.SHA256(), san=["api.billing.example"],
    )
    save_private_pem(server_key, PKI / "server-tls.key")
    save_cert(server, PKI / "server-tls.crt")

    # CRT-04  client mTLS RSA-2048, signé par l'intermédiaire
    client_key = gen_rsa(2048)
    client = build_cert(
        name("mtls-client.billing.example"), inter.subject,
        client_key.public_key(), inter_key, hash_alg=hashes.SHA256(),
    )
    save_private_pem(client_key, PKI / "client-mtls.key")
    save_cert(client, PKI / "client-mtls.crt")

    # CRT-05  signature de factures RSA-2048 — RÉUTILISE la clé de CRT-04 (anti-pattern)
    facture = build_cert(
        name("facture-signer.billing.example"), inter.subject,
        client_key.public_key(), inter_key, hash_alg=hashes.SHA256(),
    )
    save_private_pem(client_key, PKI / "facture-signing.key")  # même clé que client-mtls
    save_cert(facture, PKI / "facture-signing.crt")

    # CRT-06  ancien serveur RSA-1024 / SHA-1, auto-signé, EXPIRÉ (via openssl)
    openssl_selfsigned_sha1(
        1024, "old.billing.example", PKI / "old-server.crt",
        out_key=PKI / "old-server.key", expired=True,
    )

    # CRT-07  certificat oublié dans une sauvegarde (.bak), RSA-2048 / SHA-1 (via openssl)
    openssl_selfsigned_sha1(
        2048, "legacy.billing.example", PKI / "backup" / "server-tls.crt.bak",
        out_key=None,  # clé non conservée pour ce .bak
    )

    # CRT-08  auto-signé de supervision RSA-2048
    mon_key = gen_rsa(2048)
    mon = build_cert(
        name("monitoring.billing.example"), name("monitoring.billing.example"),
        mon_key.public_key(), mon_key, hash_alg=hashes.SHA256(),
    )
    save_private_pem(mon_key, PKI / "monitoring-selfsigned.key")
    save_cert(mon, PKI / "monitoring-selfsigned.crt")

    # CRT-09  répondeur OCSP RSA-2048 / SHA-256, signé par l'intermédiaire
    ocsp_key = gen_rsa(2048)
    ocsp = build_cert(
        name("ocsp.billing.example"), inter.subject,
        ocsp_key.public_key(), inter_key, hash_alg=hashes.SHA256(),
    )
    save_private_pem(ocsp_key, PKI / "ocsp-responder.key")
    save_cert(ocsp, PKI / "ocsp-responder.crt")

    # CRT-10  certificat partenaire importé RSA-2048 exposant e=3, auto-signé
    partner_key = gen_rsa(2048, public_exponent=3)
    partner = build_cert(
        name("partner.example"), name("partner.example"),
        partner_key.public_key(), partner_key, hash_alg=hashes.SHA256(),
    )
    save_private_pem(partner_key, PKI / "partner-imported.key")
    save_cert(partner, PKI / "partner-imported.crt")

    # API-03  clé de signature JWT RS256 (RSA-2048)
    save_private_pem(gen_rsa(2048), PKI / "jwt-rs256.key")

    # API-18  clé de chiffrement des factures (RSA-2048) — la publique est référencée
    inv_key = gen_rsa(2048)
    save_private_pem(inv_key, PKI / "invoice-enc.key")
    save_public_pem(inv_key, PKI / "invoice-enc.pub")

    # BKP-01  clé de sauvegarde RSA-3072
    bkp_key = gen_rsa(3072)
    save_private_pem(bkp_key, PKI / "backup-rsa3072.key")
    save_public_pem(bkp_key, PKI / "backup-rsa3072.pub")

    # NGX-05  paramètres Diffie-Hellman 2048 bits
    params = dh.generate_parameters(generator=2, key_size=2048)
    (PKI / "dhparam.pem").write_bytes(
        params.parameter_bytes(
            serialization.Encoding.PEM, serialization.ParameterFormat.PKCS3
        )
    )

    # Clés d'hôte SSH
    save_ssh(gen_rsa(2048), SSH / "ssh_host_rsa_key")               # SSH-01
    save_ssh(gen_ec(ec.SECP256R1()), SSH / "ssh_host_ecdsa_key")    # SSH-02
    save_ssh(ed25519.Ed25519PrivateKey.generate(), SSH / "ssh_host_ed25519_key")  # SSH-03

    # SSH-07  clé admin Ed25519 -> authorized_keys
    admin_pub = save_ssh(ed25519.Ed25519PrivateKey.generate(), SSH / "admin_ed25519")
    (SSH / "authorized_keys").write_text(admin_pub + " admin@billing.example\n")

    print("Génération terminée : pki/ et ssh/ régénérés.")


if __name__ == "__main__":
    main()
