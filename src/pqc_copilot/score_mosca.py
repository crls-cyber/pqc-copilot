"""Analyse de risque quantique déterministe (inégalité de Mosca).

Pour chaque actif cryptographique (CryptoFinding), on calcule sans LLM :

- l'exposition quantique : cassé par Shor (asymétrique), affaibli par Grover
  (symétrique à petite clé) ou résistant ;
- le statut classique : à bannir / déprécié bientôt / robuste ;
- le verdict de Mosca (x + y > z) pour deux horizons de menace ;
- la priorité de migration (P0 immédiat → P3 surveiller) ;
- la crypto-agilité (agile / modéré / rigide).

Références (cours SupDeVinci 2026, sujet Projet 7) : Shor casse RSA/DH/ECC ;
Grover impose AES-256 ; viser ≥ 128 bits ; NIST situe la menace en 2030-2035.
"""
from __future__ import annotations

import collections
import re
from dataclasses import dataclass, field

from .modeles import CryptoFinding

# --- Exposition quantique --------------------------------------------------
CASSE_PAR_SHOR = "cassé_par_shor"          # asymétrique : factorisation / log discret
AFFAIBLI_PAR_GROVER = "affaibli_par_grover"  # symétrique à petite clé (≤ 128 bits)
RESISTANT = "résistant"                     # symétrique fort, hachage fort
SANS_OBJET = "sans_objet"                   # ni algo cassable, ni matériel migrable (CSPRNG, deps)

# --- Statut classique ------------------------------------------------------
A_BANNIR = "à_bannir"
DEPRECIE_PROCHE = "déprécié_proche"
ROBUSTE = "robuste"

# --- Agilité ---------------------------------------------------------------
AGILE = "agile"
MODERE = "modéré"
RIGIDE = "rigide"

# Motifs asymétriques (cassés par Shor) : recherche de sous-chaîne en minuscules.
_MOTIFS_SHOR = ("rsa", "dsa", "ecdsa", "ecdh", "ecdhe", "dhe", "ed25519", "eddsa",
                "x25519", "curve25519", "diffie", "secp", "pades")
# Protocoles de transport dont l'échange de clé est classique → harvest-now-decrypt-later.
_MOTIFS_TRANSPORT_EXPOSE = ("tls", "curve25519", "diffie")

_RE_AES128 = re.compile(r"aes[-_]?128", re.I)
_RE_AES256 = re.compile(r"aes[-_]?256", re.I)


@dataclass
class ParametresMosca:
    """Durées de l'inégalité de Mosca, auditables et reproductibles."""
    x_ans: int = 10          # durée de confidentialité des données (SI facturation)
    y_ans: int = 3           # durée de migration
    annee: int = 2026        # année de référence (figée pour la reproductibilité)
    horizons: dict[str, int] = field(default_factory=lambda: {"prudent": 2030, "central": 2035})


def _a_motif(prim_bas: str, motifs) -> bool:
    return any(m in prim_bas for m in motifs)


def exposition_quantique(f: CryptoFinding) -> str:
    """Classe l'exposition d'un actif à un ordinateur quantique."""
    p = f.primitive.lower()

    if "dependance" in f.details:
        return SANS_OBJET  # composant logiciel (lib), pas un algorithme à migrer

    if f.type == "certificate":
        return CASSE_PAR_SHOR  # RSA / ECDSA : factorisation ou log discret elliptique

    if f.type == "protocol":
        if _a_motif(p, _MOTIFS_TRANSPORT_EXPOSE) or _a_motif(p, _MOTIFS_SHOR):
            return CASSE_PAR_SHOR  # échange de clé classique capté aujourd'hui
        return RESISTANT  # ex. OpenPGP de sauvegarde symétrique AES-256

    if f.type == "related-crypto-material":
        if _a_motif(p, _MOTIFS_SHOR) or p == "dh":
            return CASSE_PAR_SHOR
        return SANS_OBJET  # CSPRNG, secret HMAC, clé en dur/réutilisée

    # type == "algorithm"
    if "pbkdf2" in p or "bcrypt" in p or p.startswith("sha-") or "hmac" in p:
        return RESISTANT  # hachage/MAC/KDF : Grover n'impose pas de migration
    if p in ("md5", "rc4") or "base64" in p or "alg=none" in p:
        return SANS_OBJET  # cassé classiquement ou non chiffrant
    if _a_motif(p, _MOTIFS_SHOR):
        return CASSE_PAR_SHOR
    # symétriques
    if _RE_AES128.search(p) or "3des" in p or p.startswith("des"):
        return AFFAIBLI_PAR_GROVER
    if _RE_AES256.search(p) or "chacha" in p or "aes" in p:
        return RESISTANT
    if "cryptography" in p or "pyjwt" in p:
        return SANS_OBJET  # dépendance logicielle
    return RESISTANT


def statut_classique(f: CryptoFinding) -> str:
    """Classe la robustesse classique (indépendante du quantique)."""
    p = f.primitive.lower()
    d = f.details

    # Anti-patterns et primitives cassées -> à bannir
    if p in ("rc4", "md5") or "3des" in p or "base64" in p or "alg=none" in p:
        return A_BANNIR
    if p in ("clé réutilisée", "clé symétrique en dur"):
        return A_BANNIR
    if "1024" in p:  # RSA-1024, DSA-1024
        return A_BANNIR
    if "group14-sha1" in p:
        return A_BANNIR  # échange de clé haché en SHA-1
    if re.search(r"-sha$", p):
        return A_BANNIR  # suite TLS à MAC SHA-1 (ex. AES128-SHA)

    # Signaux portés par les détails (certificats)
    if d.get("expired") is True:
        return A_BANNIR
    sig = str(d.get("signature_algorithm", "")).lower()
    if "sha1" in sig or "md5" in sig:
        return A_BANNIR
    if d.get("public_exponent") == 3:
        return A_BANNIR
    taille = d.get("key_size")
    if isinstance(taille, int) and taille <= 1024:
        return A_BANNIR

    # Faiblesses à moderniser -> déprécié bientôt
    if "aes-ecb" in p:
        return A_BANNIR  # ECB : fuite de structure
    if "aes-cbc" in p:
        return DEPRECIE_PROCHE  # mode non authentifié / IV statique
    if _RE_AES128.search(p):
        return DEPRECIE_PROCHE
    if "hmac-sha1" in p:
        return DEPRECIE_PROCHE
    if "pkcs#1 v1.5" in p or "pkcs1" in p:
        return DEPRECIE_PROCHE  # bourrage obsolète
    if "tls 1.2" in p:
        return DEPRECIE_PROCHE
    if d.get("self_signed") is True:
        return DEPRECIE_PROCHE  # anomalie PKI

    return ROBUSTE


def agilite(f: CryptoFinding) -> str:
    """Estime le cout de remplacement d'un algorithme selon son point d'ancrage
    dans le SI (les trois leviers du sujet, 5.3) :
    - configuration (nginx/sshd)  -> AGILE  : une ligne a changer ;
    - dependance logicielle       -> MODERE : mettre a jour / remplacer la lib ;
    - code en dur (cle/algo fige)  -> RIGIDE : refactorisation necessaire.
    """
    p = f.primitive.lower()
    if p in ("clé réutilisée", "clé symétrique en dur") or "alg=none" in p \
            or "base64" in p or f.details.get("public_exponent") == 3:
        return RIGIDE  # algo/clé figé dans le code -> refactor
    if f.outil in ("scan_tls_lab", "scan_ssh"):
        return AGILE  # négocié en configuration -> une ligne à changer
    if "dependance" in f.details or "cryptography" in p or "pyjwt" in p:
        return MODERE  # fournie par une dependance -> maj / remplacement de la lib
    return MODERE  # code applicatif via une bibliotheque -> modification ciblee


def _mosca(expose_shor: bool, params: ParametresMosca) -> dict:
    """Applique x + y > z pour chaque horizon de menace."""
    res = {}
    for nom, annee_menace in params.horizons.items():
        z = annee_menace - params.annee
        res[nom] = {
            "annee_menace": annee_menace,
            "z_ans": z,
            "expose": expose_shor and (params.x_ans + params.y_ans > z),
        }
    return res


def _priorite(exposition: str, statut: str, mosca: dict) -> str:
    """P0 immédiat, P1 migration PQC, P2 modernisation, P3 surveillance."""
    if statut == A_BANNIR:
        return "P0"
    if exposition == CASSE_PAR_SHOR and any(h["expose"] for h in mosca.values()):
        return "P1"
    if exposition == AFFAIBLI_PAR_GROVER or statut == DEPRECIE_PROCHE:
        return "P2"
    return "P3"


def evaluer_actif(f: CryptoFinding, params: ParametresMosca) -> dict:
    exposition = exposition_quantique(f)
    statut = statut_classique(f)
    mosca = _mosca(exposition == CASSE_PAR_SHOR, params)
    return {
        "emplacement": f.emplacement,
        "type": f.type,
        "primitive": f.primitive,
        "outil": f.outil,
        "exposition_quantique": exposition,
        "statut_classique": statut,
        "mosca": mosca,
        "priorite": _priorite(exposition, statut, mosca),
        "agilite": agilite(f),
    }


def score_mosca(findings: list[CryptoFinding], params: ParametresMosca | None = None) -> dict:
    """Évalue tous les actifs et produit un résumé global déterministe."""
    params = params or ParametresMosca()
    actifs = [evaluer_actif(f, params) for f in findings]

    par_priorite = collections.Counter(a["priorite"] for a in actifs)
    par_exposition = collections.Counter(a["exposition_quantique"] for a in actifs)
    par_agilite = collections.Counter(a["agilite"] for a in actifs)

    exposes_mosca = {
        nom: sum(1 for a in actifs if a["mosca"][nom]["expose"])
        for nom in params.horizons
    }
    n_agilite = sum(par_agilite.values())
    taux_agile = round(100 * par_agilite[AGILE] / n_agilite, 1) if n_agilite else 0.0

    return {
        "parametres": {
            "x_ans": params.x_ans, "y_ans": params.y_ans,
            "annee": params.annee, "horizons": dict(params.horizons),
        },
        "actifs": actifs,
        "resume": {
            "total": len(actifs),
            "par_priorite": {p: par_priorite.get(p, 0) for p in ("P0", "P1", "P2", "P3")},
            "par_exposition": dict(par_exposition),
            "mosca_exposes": exposes_mosca,
            "agilite": dict(par_agilite),
            "taux_agilite_pct": taux_agile,
        },
    }
