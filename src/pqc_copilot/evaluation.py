"""Évaluation de l'inventaire contre la vérité terrain (rappel / précision).

On apparie chaque actif planté (vérité terrain) à au plus une trouvaille
(CryptoFinding), selon trois critères combinés :

1. même ressource (fichier) après normalisation des deux côtés ;
2. type compatible ;
3. similarité de primitive (indice de Jaccard sur des jetons normalisés),
   pour départager quand un fichier porte plusieurs actifs.

L'appariement est glouton par similarité décroissante. On en déduit :

- rappel = actifs détectés / total (et rappel sur les seuls actifs cachés) ;
- précision = trouvailles correctes / total trouvailles ;
- les mêmes deux taux **ventilés par type d'actif** (le sujet les exige
  « global et par type d'actif ») ;
- la liste nominative des faux négatifs (actifs ratés) et des faux positifs.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from .modeles import CryptoFinding

SEUIL_SIMILARITE = 0.1

# jetons de liaison non discriminants, retirés avant comparaison des primitives
_STOP = {"de", "la", "le", "les", "des", "du", "en", "sans", "via", "et", "ou",
         "au", "aux", "un", "une", "par", "pour", "clé", "cle", "cles"}


def normaliser_ressource(emplacement: str) -> str:
    """Réduit un emplacement (vérité ou finding) au chemin de fichier relatif."""
    s = re.split(r"\s+[—–]\s+", emplacement)[0].strip()  # retire « — description » (vérité)
    s = re.sub(r":\d+$", "", s)                           # retire « :ligne » (finding)
    m = re.search(r"si_[^/]+/(.+)$", s)               # retire le préfixe absolu (finding)
    if m:
        s = m.group(1)
    return s.strip().strip("/")


def jetons_primitive(primitive: str) -> set[str]:
    """Extrait les jetons alphanumériques significatifs d'un libellé de primitive."""
    bruts = re.findall(r"[^\W_]+", primitive.lower(), re.UNICODE)
    return {t for t in bruts if (t not in _STOP and len(t) >= 2) or t.isdigit()}


def similarite(prim_vt: str, prim_find: str) -> float:
    """Indice de Jaccard entre les jetons de deux primitives."""
    a, b = jetons_primitive(prim_vt), jetons_primitive(prim_find)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def charger_verite(chemin: str | Path) -> list[dict]:
    return yaml.safe_load(Path(chemin).read_text(encoding="utf-8"))["actifs"]


def apparier(findings: list[CryptoFinding], actifs: list[dict]) -> tuple[dict, dict]:
    """Appariement glouton actif<->finding. Renvoie (actif_idx->finding_idx, inverse)."""
    res_find = [(i, normaliser_ressource(f.emplacement), f.type, f.primitive)
                for i, f in enumerate(findings)]
    res_act = [(j, normaliser_ressource(a["emplacement"]), a["type"], str(a.get("primitive", "")))
               for j, a in enumerate(actifs)]

    actif_vers_finding: dict[int, int] = {}
    finding_vers_actif: dict[int, int] = {}

    # Passe 1 : similarité de primitive >= seuil, glouton par similarité décroissante.
    paires = []
    for j, rj, tj, pj in res_act:
        for i, ri, ti, pi in res_find:
            if tj == ti and rj == ri:
                s = similarite(pj, pi)
                if s >= SEUIL_SIMILARITE:
                    paires.append((s, j, i))
    paires.sort(key=lambda t: t[0], reverse=True)
    for _s, j, i in paires:
        if j in actif_vers_finding or i in finding_vers_actif:
            continue
        actif_vers_finding[j] = i
        finding_vers_actif[i] = j

    # Passe 2 : un actif non apparié dont le fichier + type ne laisse qu'un seul
    # finding candidat restant lui correspond, même si les libellés diffèrent
    # (ex. « clé réutilisée » détectée pour un actif nommé RSA-2048).
    for j, rj, tj, pj in res_act:
        if j in actif_vers_finding:
            continue
        candidats = [i for i, ri, ti, _p in res_find
                     if i not in finding_vers_actif and tj == ti and rj == ri]
        if len(candidats) == 1:
            actif_vers_finding[j] = candidats[0]
            finding_vers_actif[candidats[0]] = j

    return actif_vers_finding, finding_vers_actif


def evaluer_inventaire(findings: list[CryptoFinding], verite: str | Path | list[dict]) -> dict:
    """Calcule rappel/précision de l'inventaire et liste les écarts."""
    actifs = verite if isinstance(verite, list) else charger_verite(verite)
    actif_vers_finding, finding_vers_actif = apparier(findings, actifs)

    caches = [j for j, a in enumerate(actifs) if a.get("visibilite") == "cache"]
    caches_detectes = sum(1 for j in caches if j in actif_vers_finding)

    faux_negatifs = [
        {"id": a.get("id"), "type": a["type"], "primitive": a.get("primitive"),
         "ressource": normaliser_ressource(a["emplacement"]),
         "visibilite": a.get("visibilite"), "masquage": a.get("masquage")}
        for j, a in enumerate(actifs) if j not in actif_vers_finding
    ]
    faux_positifs = [
        {"type": f.type, "primitive": f.primitive, "emplacement": normaliser_ressource(f.emplacement)}
        for i, f in enumerate(findings) if i not in finding_vers_actif
    ]

    n_verite, n_find = len(actifs), len(findings)
    n_detectes = len(actif_vers_finding)
    n_corrects = len(finding_vers_actif)

    def pct(num, den):
        return round(100 * num / den, 1) if den else 0.0

    # Ventilation par type d'actif. L'appariement n'associe que des types
    # identiques, donc un actif détecté et la trouvaille qui le couvre tombent
    # toujours dans la même ligne : les deux taux restent cohérents entre eux.
    # Les types sont pris des deux côtés, pour qu'un type entièrement manqué
    # (rappel nul) ou entièrement inventé (précision nulle) apparaisse quand
    # même — ce sont les deux cas qu'on veut justement voir.
    par_type: dict[str, dict] = {}
    for t in sorted({a["type"] for a in actifs} | {f.type for f in findings}):
        rangs_actifs = [j for j, a in enumerate(actifs) if a["type"] == t]
        rangs_finds = [i for i, f in enumerate(findings) if f.type == t]
        detectes_t = sum(1 for j in rangs_actifs if j in actif_vers_finding)
        corrects_t = sum(1 for i in rangs_finds if i in finding_vers_actif)
        par_type[t] = {
            "actifs_plantes": len(rangs_actifs),
            "detectes": detectes_t,
            "rappel_pct": pct(detectes_t, len(rangs_actifs)),
            "trouvailles": len(rangs_finds),
            "trouvailles_correctes": corrects_t,
            "precision_pct": pct(corrects_t, len(rangs_finds)),
        }

    return {
        "total_verite": n_verite,
        "total_caches": len(caches),
        "total_findings": n_find,
        "detectes": n_detectes,
        "rappel_pct": pct(n_detectes, n_verite),
        "caches_detectes": caches_detectes,
        "rappel_caches_pct": pct(caches_detectes, len(caches)),
        "findings_corrects": n_corrects,
        "precision_pct": pct(n_corrects, n_find),
        "par_type": par_type,
        "faux_negatifs": faux_negatifs,
        "faux_positifs": faux_positifs,
    }
