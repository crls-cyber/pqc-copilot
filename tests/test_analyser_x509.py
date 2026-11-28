"""Tests de l'outil analyser_x509."""
import datetime as dt

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import NameOID

from pqc_copilot.outils.analyser_x509 import analyser_x509

# Certificat SHA-1 réel (cryptography ne peut pas en créer, mais sait le lire).
SHA1_CERT = b"""-----BEGIN CERTIFICATE-----
MIICFDCCAX2gAwIBAgIULCMcPEDNKuferuiz/ctO8fcPujcwDQYJKoZIhvcNAQEF
BQAwHDEaMBgGA1UEAwwRc2hhMS10ZXN0LmV4YW1wbGUwHhcNMjYxMTI4MTc0MzA0
WhcNMjcxMTI4MTc0MzA0WjAcMRowGAYDVQQDDBFzaGExLXRlc3QuZXhhbXBsZTCB
nzANBgkqhkiG9w0BAQEFAAOBjQAwgYkCgYEAxj3CTjwzDVtkn/qtlIQYWmUnb707
SD0i1PBvQ3mx3gO17jxrOeSRM+RASgmSsC6x3V3I9Rb2hQlVOdHdGHQKtQvSg+WS
tZsTdCo2HC7mAJ3Knzzbk675UxIPgii1FZ47zeMySre5fg1/I0gAadp8a2ImSPV9
/32TjbiZZsYp5pUCAwEAAaNTMFEwHQYDVR0OBBYEFIqX66jPjtW5CNdSQLu/+WsP
G2m/MB8GA1UdIwQYMBaAFIqX66jPjtW5CNdSQLu/+WsPG2m/MA8GA1UdEwEB/wQF
MAMBAf8wDQYJKoZIhvcNAQEFBQADgYEAhPYidkplOk9t6LVPI1B7wid1EOawAv1Q
ryLmPEm4fYm7sP9ZLUqhnid+lKPEp/BNIG2WUs1XoZ0BDQrAiXJ+YHf00jJVYyZs
Ie9+inu/0egowVC9BF+KfXWIaBQvzZTSh8Lrv7vYnGaj07XONXITJtIWeQDmaJUo
VblO+6OERGs=
-----END CERTIFICATE-----
"""


def _selfsigned(key, cn="test.example", hash_alg=hashes.SHA256()):
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
    now = dt.datetime.now(dt.timezone.utc)
    return (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=365))
        .sign(key, hash_alg)
        .public_bytes(serialization.Encoding.PEM)
    )


def test_rsa2048_sha256(tmp_path):
    (tmp_path / "c.crt").write_bytes(_selfsigned(rsa.generate_private_key(public_exponent=65537, key_size=2048)))
    f = analyser_x509(tmp_path / "c.crt")
    assert len(f) == 1
    assert f[0].type == "certificate"
    assert f[0].primitive == "RSA-2048"
    assert f[0].details["signature_algorithm"] == "sha256"
    assert f[0].details["public_exponent"] == 65537
    assert f[0].details["self_signed"] is True


def test_ecdsa_p256(tmp_path):
    (tmp_path / "e.crt").write_bytes(_selfsigned(ec.generate_private_key(ec.SECP256R1())))
    f = analyser_x509(tmp_path / "e.crt")
    assert f[0].primitive == "ECDSA P-256"


def test_rsa_exponent_3(tmp_path):
    (tmp_path / "x.crt").write_bytes(_selfsigned(rsa.generate_private_key(public_exponent=3, key_size=2048)))
    f = analyser_x509(tmp_path / "x.crt")
    assert f[0].details["public_exponent"] == 3


def test_sha1_detected(tmp_path):
    (tmp_path / "s.crt").write_bytes(SHA1_CERT)
    f = analyser_x509(tmp_path / "s.crt")
    assert f[0].primitive == "RSA-1024"
    assert f[0].details["signature_algorithm"] == "sha1"


def test_repertoire_et_non_certs(tmp_path):
    (tmp_path / "a.crt").write_bytes(_selfsigned(rsa.generate_private_key(public_exponent=65537, key_size=2048)))
    (tmp_path / "b.crt").write_bytes(SHA1_CERT)
    (tmp_path / "cle.key").write_bytes(b"-----BEGIN PRIVATE KEY-----\nnope\n-----END PRIVATE KEY-----\n")
    (tmp_path / "notes.txt").write_bytes(b"pas un certificat")
    f = analyser_x509(tmp_path)
    assert len(f) == 2  # seuls les 2 certificats, pas la clé ni le txt


def test_fichier_inexistant_vide(tmp_path):
    assert analyser_x509(tmp_path) == []
