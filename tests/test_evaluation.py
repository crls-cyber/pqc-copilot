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


# --- ventilation par type d'actif (exigence du sujet) ----------------------
def test_par_type_separe_les_deux_taux():
    actifs = [
        _vt("A1", "algorithm", "RSA-2048", "api/a.py — x"),
        _vt("A2", "algorithm", "MD5", "api/b.py — y"),          # jamais détecté
        _vt("C1", "certificate", "ECDSA P-256", "pki/s.crt — z"),
    ]
    findings = [
        _f("algorithm", "RSA-2048", "/x/si_billing_A/api/a.py:1"),
        _f("certificate", "ECDSA P-256", "/x/si_billing_A/pki/s.crt"),
        _f("certificate", "RSA-4096", "/x/si_billing_A/pki/inconnu.crt"),  # bruit
    ]
    pt = evaluer_inventaire(findings, actifs)["par_type"]

    assert pt["algorithm"]["actifs_plantes"] == 2
    assert pt["algorithm"]["detectes"] == 1
    assert pt["algorithm"]["rappel_pct"] == 50.0
    assert pt["algorithm"]["precision_pct"] == 100.0      # 1 trouvaille, correcte

    assert pt["certificate"]["rappel_pct"] == 100.0       # le seul certificat est vu
    assert pt["certificate"]["trouvailles"] == 2
    assert pt["certificate"]["precision_pct"] == 50.0     # dont une inventée


def test_par_type_couvre_un_type_entierement_manque():
    # un type présent dans la vérité mais dans aucune trouvaille doit apparaître
    actifs = [_vt("P1", "protocol", "TLS 1.0", "nginx/a.conf — x")]
    findings = [_f("algorithm", "AES-256-GCM", "/x/si_billing_A/api/z.py:1")]
    pt = evaluer_inventaire(findings, actifs)["par_type"]
    assert pt["protocol"]["rappel_pct"] == 0.0
    assert pt["protocol"]["trouvailles"] == 0
    assert pt["protocol"]["precision_pct"] == 0.0
    # et un type inventé de toutes pièces apparaît aussi, à précision nulle
    assert pt["algorithm"]["actifs_plantes"] == 0
    assert pt["algorithm"]["precision_pct"] == 0.0


def test_par_type_se_recompose_en_global():
    actifs = [
        _vt("A1", "algorithm", "RSA-2048", "api/a.py — x"),
        _vt("A2", "algorithm", "MD5", "api/b.py — y"),
        _vt("C1", "certificate", "ECDSA P-256", "pki/s.crt — z"),
        _vt("K1", "related-crypto-material", "clé SSH", "ssh/id — w"),
    ]
    findings = [
        _f("algorithm", "RSA-2048", "/x/si_billing_A/api/a.py:1"),
        _f("certificate", "ECDSA P-256", "/x/si_billing_A/pki/s.crt"),
        _f("protocol", "TLS 1.3", "/x/si_billing_A/nginx/t.conf:4"),
    ]
    r = evaluer_inventaire(findings, actifs)
    pt = r["par_type"]
    # Les lignes doivent sommer aux totaux globaux : c'est le garde-fou qui
    # garantit qu'aucun actif ni aucune trouvaille n'est compté deux fois.
    assert sum(v["actifs_plantes"] for v in pt.values()) == r["total_verite"]
    assert sum(v["trouvailles"] for v in pt.values()) == r["total_findings"]
    assert sum(v["detectes"] for v in pt.values()) == r["detectes"]
    assert sum(v["trouvailles_correctes"] for v in pt.values()) == r["findings_corrects"]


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
