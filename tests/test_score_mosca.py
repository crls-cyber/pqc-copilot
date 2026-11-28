"""Tests de l'analyse de risque quantique déterministe (Mosca)."""
from pqc_copilot.modeles import CryptoFinding
from pqc_copilot.score_mosca import (
    A_BANNIR,
    AFFAIBLI_PAR_GROVER,
    AGILE,
    CASSE_PAR_SHOR,
    DEPRECIE_PROCHE,
    RESISTANT,
    RIGIDE,
    ROBUSTE,
    SANS_OBJET,
    ParametresMosca,
    agilite,
    evaluer_actif,
    exposition_quantique,
    score_mosca,
    statut_classique,
)


def _f(type_, primitive, outil="semgrep_crypto", **details):
    return CryptoFinding(type=type_, primitive=primitive, emplacement="x", outil=outil, details=details)


# --- exposition quantique --------------------------------------------------
def test_expo_asymetrique_casse_par_shor():
    assert exposition_quantique(_f("certificate", "RSA-2048")) == CASSE_PAR_SHOR
    assert exposition_quantique(_f("algorithm", "RSA-OAEP")) == CASSE_PAR_SHOR
    assert exposition_quantique(_f("related-crypto-material", "Ed25519")) == CASSE_PAR_SHOR


def test_expo_transport_tls_casse_par_shor():
    # harvest-now-decrypt-later : l'échange de clé classique est capté aujourd'hui
    assert exposition_quantique(_f("protocol", "TLS 1.3")) == CASSE_PAR_SHOR


def test_expo_symetrique():
    assert exposition_quantique(_f("algorithm", "AES-256-GCM")) == RESISTANT
    assert exposition_quantique(_f("algorithm", "AES-128-CBC")) == AFFAIBLI_PAR_GROVER
    assert exposition_quantique(_f("algorithm", "3DES-CBC")) == AFFAIBLI_PAR_GROVER


def test_expo_sans_objet():
    assert exposition_quantique(_f("algorithm", "MD5")) == SANS_OBJET
    assert exposition_quantique(_f("algorithm", "RC4")) == SANS_OBJET
    assert exposition_quantique(_f("related-crypto-material", "CSPRNG")) == SANS_OBJET
    # dépendance logicielle, repérée par la clé de détail, pas par le mot « RSA »
    assert exposition_quantique(_f("algorithm", "cryptography (AES/RSA)", dependance="cryptography")) == SANS_OBJET


# --- statut classique ------------------------------------------------------
def test_statut_a_bannir():
    assert statut_classique(_f("algorithm", "MD5")) == A_BANNIR
    assert statut_classique(_f("algorithm", "RC4")) == A_BANNIR
    assert statut_classique(_f("algorithm", "AES128-SHA")) == A_BANNIR  # MAC SHA-1
    assert statut_classique(_f("related-crypto-material", "clé réutilisée")) == A_BANNIR
    assert statut_classique(_f("certificate", "RSA-1024", key_size=1024)) == A_BANNIR
    assert statut_classique(_f("certificate", "RSA-2048", expired=True)) == A_BANNIR
    assert statut_classique(_f("certificate", "RSA-2048", public_exponent=3)) == A_BANNIR
    assert statut_classique(_f("certificate", "RSA-2048", signature_algorithm="sha1")) == A_BANNIR


def test_statut_deprecie_proche():
    assert statut_classique(_f("algorithm", "HMAC-SHA1")) == DEPRECIE_PROCHE
    assert statut_classique(_f("algorithm", "AES-128-CBC")) == DEPRECIE_PROCHE
    assert statut_classique(_f("protocol", "TLS 1.2")) == DEPRECIE_PROCHE


def test_statut_robuste():
    assert statut_classique(_f("algorithm", "AES-256-GCM")) == ROBUSTE
    assert statut_classique(_f("algorithm", "SHA-256")) == ROBUSTE
    assert statut_classique(_f("certificate", "ECDSA P-384", signature_algorithm="sha384")) == ROBUSTE


# --- agilité ---------------------------------------------------------------
def test_agilite():
    assert agilite(_f("related-crypto-material", "clé symétrique en dur")) == RIGIDE
    assert agilite(_f("certificate", "RSA-2048", public_exponent=3)) == RIGIDE
    assert agilite(_f("protocol", "TLS 1.3", outil="scan_tls_lab")) == AGILE
    assert agilite(_f("related-crypto-material", "curve25519-sha256", outil="scan_ssh")) == AGILE
    assert agilite(_f("algorithm", "AES-256-GCM")) == "modéré"


# --- Mosca et priorité -----------------------------------------------------
def test_mosca_actif_shor_expose_aux_deux_horizons():
    a = evaluer_actif(_f("certificate", "RSA-2048", signature_algorithm="sha256"), ParametresMosca())
    assert a["exposition_quantique"] == CASSE_PAR_SHOR
    assert a["mosca"]["prudent"]["expose"] is True   # x+y=13 > z=4
    assert a["mosca"]["central"]["expose"] is True   # x+y=13 > z=9
    assert a["priorite"] == "P1"


def test_mosca_non_declenche_si_horizon_lointain():
    # preuve que la règle n'est pas « toujours exposé » : z=24 > x+y=13
    p = ParametresMosca(x_ans=10, y_ans=3, annee=2026, horizons={"lointain": 2050})
    a = evaluer_actif(_f("certificate", "RSA-2048", signature_algorithm="sha256"), p)
    assert a["mosca"]["lointain"]["expose"] is False


def test_mosca_non_declenche_pour_resistant():
    a = evaluer_actif(_f("algorithm", "AES-256-GCM"), ParametresMosca())
    assert a["mosca"]["prudent"]["expose"] is False
    assert a["priorite"] == "P3"


def test_priorite_p0_l_emporte_sur_quantique():
    # un cert asymétrique mais déjà cassé classiquement -> P0, pas P1
    a = evaluer_actif(_f("certificate", "RSA-1024", key_size=1024), ParametresMosca())
    assert a["priorite"] == "P0"


def test_priorite_p2_pour_grover():
    a = evaluer_actif(_f("algorithm", "AES-128-GCM"), ParametresMosca())
    assert a["priorite"] == "P2"


# --- synthèse globale ------------------------------------------------------
def test_score_mosca_resume():
    findings = [
        _f("algorithm", "MD5"),
        _f("certificate", "RSA-2048", signature_algorithm="sha256"),
        _f("algorithm", "AES-256-GCM"),
        _f("protocol", "TLS 1.3", outil="scan_tls_lab"),
    ]
    res = score_mosca(findings)
    r = res["resume"]
    assert r["total"] == 4
    assert r["par_priorite"]["P0"] == 1          # MD5
    assert r["par_priorite"]["P1"] == 2          # RSA cert + TLS 1.3
    assert r["mosca_exposes"]["prudent"] == 2    # les deux actifs Shor
    assert 0.0 <= r["taux_agilite_pct"] <= 100.0
    assert res["parametres"]["x_ans"] == 10
