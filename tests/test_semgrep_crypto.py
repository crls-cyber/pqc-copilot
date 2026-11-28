"""Tests de l'outil semgrep_crypto (scanner déterministe AST + motifs)."""
from pqc_copilot.outils.semgrep_crypto import semgrep_crypto


def _py(tmp_path, code, nom="m.py"):
    p = tmp_path / nom
    p.write_text(code)
    return p


def _prims(findings):
    return {f.primitive for f in findings}


def test_hashlib(tmp_path):
    f = semgrep_crypto(_py(tmp_path, "import hashlib\nhashlib.md5(b'a')\nhashlib.sha256(b'b')\n"))
    assert _prims(f) == {"MD5", "SHA-256"}


def test_hmac_sha256_et_sha1(tmp_path):
    code = ("import hmac, hashlib\n"
            "hmac.new(k, m, hashlib.sha256)\n"
            "hmac.new(k, m, hashlib.sha1)\n")
    assert _prims(semgrep_crypto(_py(tmp_path, code))) == {"HMAC-SHA256", "HMAC-SHA1"}


def test_jwt_algorithmes(tmp_path):
    code = ('import jwt\n'
            'jwt.encode(c, k, algorithm="HS256")\n'
            'jwt.encode(c, k, algorithm="RS256")\n')
    assert _prims(semgrep_crypto(_py(tmp_path, code))) == {"HMAC-SHA256", "RSA-2048"}


def test_jwt_alg_none(tmp_path):
    code = ('import jwt\n'
            'jwt.decode(t, k, algorithms=["HS256", "none"], options={"verify_signature": False})\n')
    assert "JWT alg=none" in _prims(semgrep_crypto(_py(tmp_path, code)))


def test_cipher_aes_vs_3des(tmp_path):
    code = ("from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes\n"
            "Cipher(algorithms.AES(k), modes.CBC(iv))\n"
            "Cipher(algorithms.AES(k), modes.ECB())\n"
            "Cipher(algorithms.TripleDES(k), modes.CBC(iv))\n")
    assert _prims(semgrep_crypto(_py(tmp_path, code))) == {"AES-CBC", "AES-ECB", "3DES-CBC"}


def test_cle_en_dur(tmp_path):
    code = 'SECRET_KEY = bytes.fromhex("00112233445566778899aabbccddeeff")\n'
    f = semgrep_crypto(_py(tmp_path, code))
    assert any(x.primitive == "clé symétrique en dur" for x in f)


def test_base64_obfuscation(tmp_path):
    f = semgrep_crypto(_py(tmp_path, "import base64\nbase64.b64encode(v)\n"))
    assert "base64 (obfuscation)" in _prims(f)


def test_pades_marqueur(tmp_path):
    f = semgrep_crypto(_py(tmp_path, 'PROFILE = "PAdES-B-T"\n'))
    assert "PAdES" in _prims(f)


def test_dedoublonnage(tmp_path):
    code = "import hashlib\nhashlib.sha256(a)\nhashlib.sha256(b)\n"
    f = semgrep_crypto(_py(tmp_path, code))
    assert len([x for x in f if x.primitive == "SHA-256"]) == 1


def test_config_rc4(tmp_path):
    p = tmp_path / "notifier.conf"
    p.write_text("cipher = RC4\n")
    assert "RC4" in _prims(semgrep_crypto(p))


def test_backup_gpg(tmp_path):
    p = tmp_path / "backup.sh"
    p.write_text("gpg --encrypt --cipher-algo AES256 fichier\n")
    assert _prims(semgrep_crypto(p)) == {"OpenPGP", "AES-256"}


def test_requirements(tmp_path):
    p = tmp_path / "requirements.txt"
    p.write_text("fastapi>=0.110\ncryptography>=42.0\npyjwt>=2.8\nbcrypt>=4.1\n")
    prims = _prims(semgrep_crypto(p))
    assert "cryptography (AES/RSA)" in prims
    assert "pyjwt (HMAC/RSA)" in prims
    assert "bcrypt" in prims


def test_env_example_secret(tmp_path):
    p = tmp_path / ".env.example"
    p.write_text("TIMESTAMP_HMAC_SECRET=deadbeef\n")
    assert "secret HMAC" in _prims(semgrep_crypto(p))
