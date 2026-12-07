"""Tests des parsers et de l'analyse de bench_pqc (sans conteneur)."""
from pqc_copilot.outils.bench_pqc import analyser, parser_mesures

# Sortie figée reproduisant le format réel de mesurer.sh (valeurs constatées sur
# le conteneur OpenSSL 3.5 ; les débits de handshake sont des exemples plausibles).
SORTIE = """\
env.openssl=OpenSSL 3.5.9 29 Sep 2026
taille.signature.ML-DSA-65=3309
taille.signature.SLH-DSA-192f=35664
taille.signature.SLH-DSA-192s=16224
taille.signature.ECDSA-P256=72
taille.signature.RSA-2048=256
taille.pubkey_sig.ML-DSA-65=1974
taille.pubkey_sig.ECDSA-P256=91
taille.pubkey_sig.RSA-2048=294
taille.cert.ML-DSA-65=5520
taille.cert.ECDSA-P256=396
taille.cert.RSA-2048=791
taille.kem_pubkey.ML-KEM-768=1206
taille.kem_pubkey.X25519=44
taille.kem_chiffre.ML-KEM-768=1088
taille.chaine.cert_root=5540
taille.chaine.cert_inter=5551
taille.chaine.cert_leaf=5593
taille.chaine.handshake_certs=11144
temps.op_us.ML-DSA-65.keygen=7200
temps.op_us.ML-DSA-65.sign=9600
temps.op_us.ML-DSA-65.verify=6400
temps.op_us.SLH-DSA-192f.keygen=7800
temps.op_us.SLH-DSA-192f.sign=47000
temps.op_us.SLH-DSA-192f.verify=8200
temps.op_us.SLH-DSA-192s.keygen=86000
temps.op_us.SLH-DSA-192s.sign=792000
temps.op_us.SLH-DSA-192s.verify=7300
temps.handshake_cps.ECDSA-P256_X25519=2500.0
temps.handshake_cps.ECDSA-P256_X25519MLKEM768=2058.67
temps.handshake_cps.RSA-2048_X25519=2300.0
temps.handshake_cps.ML-DSA-65_X25519=2100.0
temps.handshake_cps.ML-DSA-65_X25519MLKEM768=2000.0
"""


def test_parser_convertit_les_types():
    plat = parser_mesures(SORTIE)
    assert plat["taille.signature.ML-DSA-65"] == 3309          # int
    assert plat["temps.handshake_cps.ECDSA-P256_X25519MLKEM768"] == 2058.67  # float
    assert plat["env.openssl"].startswith("OpenSSL 3.5")       # str
    assert isinstance(plat["taille.kem_pubkey.X25519"], int)


def test_parser_ignore_lignes_vides_et_commentaires():
    plat = parser_mesures("# un commentaire\n\ntaille.cert.X=10\nbruit sans egal\n")
    assert plat == {"taille.cert.X": 10}


def test_analyser_structure_les_tailles():
    m = analyser(parser_mesures(SORTIE))
    assert m["tailles_octets"]["signature"]["ML-DSA-65"] == 3309
    assert m["tailles_octets"]["kem_pubkey"]["X25519"] == 44
    assert m["tailles_octets"]["certificat"]["ECDSA-P256"] == 396
    assert m["environnement"]["openssl"].startswith("OpenSSL 3.5")


def test_analyser_calcule_les_surcouts():
    m = analyser(parser_mesures(SORTIE))
    s = m["surcouts"]
    assert s["signature_mldsa65_vs_ecdsa_p256"] == round(3309 / 72, 1)      # ~46.0
    assert s["kem_mlkem768_vs_x25519"] == round(1206 / 44, 1)               # ~27.4
    assert s["certificat_mldsa65_vs_ecdsa_p256"] == round(5520 / 396, 1)    # ~13.9


def test_analyser_cout_temps_en_pourcentage():
    m = analyser(parser_mesures(SORTIE))
    # tout-PQC (2000) vs classique (2500) => -20 % de débit
    assert m["surcouts"]["handshake_debit_tout_pqc_vs_classique_pct"] == -20.0


def test_analyser_temps_par_operation():
    m = analyser(parser_mesures(SORTIE))
    ops = m["temps_op_us"]
    assert ops["ML-DSA-65"]["sign"] == 9600
    assert ops["SLH-DSA-192s"]["sign"] == 792000
    assert set(ops["SLH-DSA-192f"]) == {"keygen", "sign", "verify"}


def test_analyser_surcouts_slhdsa():
    m = analyser(parser_mesures(SORTIE))
    s = m["surcouts"]
    assert s["signature_slhdsa192f_vs_mldsa65"] == round(35664 / 3309, 1)    # ~10.8
    assert s["signature_slhdsa192s_vs_mldsa65"] == round(16224 / 3309, 1)    # ~4.9
    assert s["sign_temps_slhdsa192s_vs_mldsa65"] == round(792000 / 9600, 1)  # ~82.5


def test_analyser_chaine_mldsa():
    m = analyser(parser_mesures(SORTIE))
    assert m["chaine_octets"]["handshake_certs"] == 11144
    # chaine (feuille + intermediaire, 11144) vs cert auto-signe unique (5520) => ~2.0
    assert m["surcouts"]["handshake_chaine_vs_cert_unique"] == round(11144 / 5520, 1)


def test_analyser_taille_du_chiffre_kem():
    m = analyser(parser_mesures(SORTIE))
    assert m["tailles_octets"]["kem_chiffre"]["ML-KEM-768"] == 1088
    # X25519 n'est pas un KEM : le chiffre se compare a sa cle publique ephemere
    assert m["surcouts"]["kem_chiffre_mlkem768_vs_x25519"] == round(1088 / 44, 1)


def test_analyser_latence_derivee_du_debit():
    m = analyser(parser_mesures(SORTIE))
    lat = m["handshake_latence_ms"]
    assert lat["ECDSA-P256_X25519"] == round(1000 / 2500.0, 3)          # 0.4 ms
    assert lat["ML-DSA-65_X25519MLKEM768"] == round(1000 / 2000.0, 3)   # 0.5 ms
    # une latence par configuration de debit, pas une de plus
    assert set(lat) == set(m["handshake_cps"])


def test_analyser_latence_ignore_un_debit_nul():
    # mesure_hs ecrit 0 quand s_time echoue : une division par zero serait fatale
    m = analyser(parser_mesures("temps.handshake_cps.RATEE=0\n"
                                "temps.handshake_cps.OK=500.0\n"))
    assert m["handshake_latence_ms"] == {"OK": 2.0}


def test_analyser_tolere_mesures_manquantes():
    # un sous-ensemble sans certains algos ne doit pas lever
    m = analyser(parser_mesures("taille.signature.ML-DSA-65=3309\n"))
    assert m["surcouts"]["signature_mldsa65_vs_ecdsa_p256"] is None
    assert m["surcouts"]["signature_slhdsa192f_vs_mldsa65"] is None
    assert m["surcouts"]["handshake_chaine_vs_cert_unique"] is None
    assert m["surcouts"]["kem_chiffre_mlkem768_vs_x25519"] is None
    assert m["handshake_cps"] == {}
    assert m["handshake_latence_ms"] == {}
    assert m["temps_op_us"] == {}
    assert m["chaine_octets"] == {}
    assert m["tailles_octets"]["kem_chiffre"] == {}
