"""Tests de l'outil scan_tls_lab."""
from pqc_copilot.outils.scan_tls_lab import scan_tls_lab


def _conf(tmp_path, contenu, nom="site.conf"):
    p = tmp_path / nom
    p.write_text(contenu)
    return p


def _prims(f):
    return {x.primitive for x in f}


def test_ssl_protocols(tmp_path):
    f = scan_tls_lab(_conf(tmp_path, "server {\n  ssl_protocols TLSv1.2 TLSv1.3;\n}\n"))
    assert _prims(f) == {"TLS 1.2", "TLS 1.3"}
    assert all(x.type == "protocol" for x in f)


def test_ssl_ciphers_premiere_suite(tmp_path):
    f = scan_tls_lab(_conf(tmp_path, "  ssl_ciphers ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-AES256-GCM-SHA384;\n"))
    assert _prims(f) == {"ECDHE-RSA-AES256-GCM-SHA384"}


def test_ecdh_curve_et_dhparam(tmp_path):
    conf = "  ssl_ecdh_curve X25519;\n  ssl_dhparam /etc/nginx/dhparam.pem;\n"
    f = scan_tls_lab(_conf(tmp_path, conf))
    assert _prims(f) == {"X25519", "DH"}


def test_commentaires_ignores(tmp_path):
    f = scan_tls_lab(_conf(tmp_path, "# ssl_protocols TLSv1.0;\n  ssl_protocols TLSv1.3;\n"))
    assert _prims(f) == {"TLS 1.3"}


def test_dedoublonnage_intra_fichier(tmp_path):
    # un doublon dans le même fichier ne compte qu'une fois
    (tmp_path / "a.conf").write_text("ssl_protocols TLSv1.2;\nssl_protocols TLSv1.2;\n")
    f = scan_tls_lab(tmp_path)
    assert len([x for x in f if x.primitive == "TLS 1.2"]) == 1


def test_meme_protocole_deux_fichiers_compte_double(tmp_path):
    # deux vhosts distincts déclarant le même protocole = deux actifs
    (tmp_path / "a.conf").write_text("ssl_protocols TLSv1.2;\n")
    (tmp_path / "b.conf").write_text("ssl_protocols TLSv1.2;\n")
    f = scan_tls_lab(tmp_path)
    assert len([x for x in f if x.primitive == "TLS 1.2"]) == 2


def test_repertoire_huit_actifs(tmp_path):
    (tmp_path / "tls.conf").write_text(
        "ssl_protocols TLSv1.2 TLSv1.3;\n"
        "ssl_ciphers ECDHE-RSA-AES256-GCM-SHA384;\n"
        "ssl_ecdh_curve X25519;\n"
        "ssl_dhparam /x/dhparam.pem;\n"
    )
    (tmp_path / "legacy.conf").write_text("ssl_protocols TLSv1.2;\nssl_ciphers AES256-GCM-SHA384;\n")
    (tmp_path / "snip.conf").write_text("ssl_ciphers AES128-SHA;\n")
    f = scan_tls_lab(tmp_path)
    # tls.conf: TLS1.2,TLS1.3,suite,X25519,DH (5) + legacy: TLS1.2,suite (2) + snip: suite (1)
    assert len(f) == 8


def test_vide(tmp_path):
    assert scan_tls_lab(tmp_path) == []
