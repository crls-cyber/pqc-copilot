"""Tests de l'outil scan_ssh."""
import warnings

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import dsa, ec, ed25519, rsa

from pqc_copilot.outils.scan_ssh import scan_ssh

SSHD_CONFIG = """\
# Config de test
Port 22
HostKey /etc/ssh/ssh_host_rsa_key
KexAlgorithms curve25519-sha256,ecdh-sha2-nistp256
Ciphers chacha20-poly1305@openssh.com,aes256-gcm@openssh.com
MACs hmac-sha2-256,hmac-sha2-512
PasswordAuthentication no

Match Address 10.0.0.0/8
    KexAlgorithms +diffie-hellman-group14-sha1
"""


def _priv(key, path):
    path.write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
        serialization.NoEncryption(),
    ))


def _pub_line(key, comment):
    return key.public_key().public_bytes(
        serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH,
    ).decode() + " " + comment


def _build_ssh_dir(tmp_path):
    d = tmp_path / "ssh"
    (d / "authorized_keys.d").mkdir(parents=True)
    _priv(rsa.generate_private_key(public_exponent=65537, key_size=2048), d / "ssh_host_rsa_key")
    _priv(ec.generate_private_key(ec.SECP256R1()), d / "ssh_host_ecdsa_key")
    _priv(ed25519.Ed25519PrivateKey.generate(), d / "ssh_host_ed25519_key")
    (d / "authorized_keys").write_text(
        _pub_line(ed25519.Ed25519PrivateKey.generate(), "admin@billing.example") + "\n"
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        dsa_key = dsa.generate_private_key(key_size=1024)
        (d / "authorized_keys.d" / "legacy").write_text(
            _pub_line(dsa_key, "legacy-admin@billing.example") + "\n"
        )
    (d / "sshd_config").write_text(SSHD_CONFIG)
    return d


def test_total_neuf_actifs(tmp_path):
    f = scan_ssh(_build_ssh_dir(tmp_path))
    # 3 clés hôte + 1 admin + 1 legacy DSA + 4 directives (2 KEX, Ciphers, MACs)
    assert len(f) == 9


def test_cles_hote(tmp_path):
    f = scan_ssh(_build_ssh_dir(tmp_path))
    prims = {x.primitive for x in f if x.details.get("usage") == "cle-hote-ssh"}
    assert prims == {"RSA-2048", "ECDSA P-256", "Ed25519"}


def test_cle_dsa_legacy(tmp_path):
    f = scan_ssh(_build_ssh_dir(tmp_path))
    dsa_findings = [x for x in f if x.primitive.startswith("DSA")]
    assert len(dsa_findings) == 1
    assert dsa_findings[0].primitive == "DSA-1024"
    assert "legacy" in dsa_findings[0].emplacement


def test_directives_sshd(tmp_path):
    f = scan_ssh(_build_ssh_dir(tmp_path))
    prims = {x.primitive for x in f if x.outil == "scan_ssh" and ":" in x.emplacement and "sshd_config" in x.emplacement}
    assert "curve25519-sha256" in prims          # SSH-04
    assert "chacha20-poly1305@openssh.com" in prims  # SSH-05
    assert "hmac-sha2-256" in prims              # SSH-06
    assert "diffie-hellman-group14-sha1" in prims    # SSH-08 (bloc Match)


def test_repertoire_vide(tmp_path):
    assert scan_ssh(tmp_path) == []
