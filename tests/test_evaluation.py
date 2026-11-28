"""Tests de l'évaluation rappel/précision de l'inventaire."""
from pqc_copilot.evaluation import (
    evaluer_inventaire,
    jetons_primitive,
    normaliser_ressource,
    similarite,
)
from pqc_copilot.modeles import CryptoFinding


def _vt(id_, type_, prim, empl, vis="visible", masquage=None):
    return {"id": id_, "type": type_, "primitive": prim, "emplacement": empl,
            "visibilite": vis, "masquage": masquage}


def _f(type_, prim, empl):
    return CryptoFinding(type=type_, primitive=prim, emplacement=empl, outil="t", details={})


# --- normalisation ---------------------------------------------------------
def test_normaliser_ressource_verite_et_finding_coincident():
    v = normaliser_ressource("api/core/crypto.py — chiffrement des IBAN au repos")
    f = normaliser_ressource("/home/x/si_billing_A/api/core/crypto.py:29")
    assert v == "api/core/crypto.py"
    assert f == "api/core/crypto.py"
    assert v == f


# --- similarité ------------------------------------------------------------
def test_similarite():
    assert similarite("AES-256-GCM", "AES-256-GCM") == 1.0
    assert similarite("AES-128-CBC (IV statique)", "AES-CBC") > 0.0
    assert similarite("RSA-2048", "AES-256-GCM") == 0.0


def test_jetons_primitive_ignore_liaisons():
    assert jetons_primitive("clé AES-128 en dur") == {"aes", "128", "dur"}


# --- rappel / précision ----------------------------------------------------
def test_inventaire_parfait():
    actifs = [
        _vt("A", "algorithm", "RSA-2048", "api/auth/jwt.py — RS256"),
        _vt("B", "algorithm", "AES-256-GCM", "api/core/crypto.py — repos"),
    ]
    findings = [
        _f("algorithm", "RSA-2048", "/x/si_billing_A/api/auth/jwt.py:18"),
        _f("algorithm", "AES-256-GCM", "/x/si_billing_A/api/core/crypto.py:20"),
    ]
    r = evaluer_inventaire(findings, actifs)
    assert r["rappel_pct"] == 100.0
    assert r["precision_pct"] == 100.0
    assert r["faux_negatifs"] == []
    assert r["faux_positifs"] == []


def test_faux_negatif_et_faux_positif():
    actifs = [_vt("A", "algorithm", "RSA-2048", "api/a.py — x"),
              _vt("B", "algorithm", "MD5", "api/b.py — y")]  # B jamais détecté
    findings = [_f("algorithm", "RSA-2048", "/x/si_billing_A/api/a.py:1"),
                _f("algorithm", "SHA-256", "/x/si_billing_A/api/c.py:1")]  # bruit
    r = evaluer_inventaire(findings, actifs)
    assert r["detectes"] == 1 and r["total_verite"] == 2
    assert r["rappel_pct"] == 50.0
    assert [fn["id"] for fn in r["faux_negatifs"]] == ["B"]
    assert len(r["faux_positifs"]) == 1


def test_passe2_apparie_candidat_unique_malgre_libelle():
    # primitive sans jeton commun, mais seul candidat du fichier+type -> apparié
    actifs = [_vt("FAC-04", "related-crypto-material", "RSA-2048", "pki/facture-signing.key — clé")]
    findings = [_f("related-crypto-material", "clé réutilisée", "/x/si_billing_A/pki/facture-signing.key")]
    r = evaluer_inventaire(findings, actifs)
    assert r["rappel_pct"] == 100.0
    assert r["faux_negatifs"] == []


def test_similarite_desambigue_deux_actifs_meme_fichier():
    actifs = [
        _vt("X", "algorithm", "AES-256-GCM", "api/core/crypto.py — repos"),
        _vt("Y", "algorithm", "AES-128-CBC (IV statique)", "api/core/crypto.py — champ"),
    ]
    findings = [
        _f("algorithm", "AES-CBC", "/x/si_billing_A/api/core/crypto.py:29"),
        _f("algorithm", "AES-256-GCM", "/x/si_billing_A/api/core/crypto.py:20"),
    ]
    r = evaluer_inventaire(findings, actifs)
    # les deux doivent être appariés correctement (GCM<->GCM, CBC<->CBC)
    assert r["rappel_pct"] == 100.0
    assert r["precision_pct"] == 100.0


def test_rappel_caches():
    actifs = [
        _vt("H1", "algorithm", "3DES", "api/legacy/x.py — mort", vis="cache", masquage="code-mort"),
        _vt("H2", "algorithm", "MD5", "api/legacy/y.py — mort", vis="cache", masquage="code-mort"),
        _vt("V1", "algorithm", "AES-256-GCM", "api/core/z.py — repos"),
    ]
    findings = [
        _f("algorithm", "3DES-CBC", "/x/si_billing_A/api/legacy/x.py:1"),   # H1 détecté
        _f("algorithm", "AES-256-GCM", "/x/si_billing_A/api/core/z.py:1"),  # V1 détecté
    ]  # H2 (MD5) raté
    r = evaluer_inventaire(findings, actifs)
    assert r["total_caches"] == 2
    assert r["caches_detectes"] == 1
    assert r["rappel_caches_pct"] == 50.0
