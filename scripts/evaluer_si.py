#!/usr/bin/env python3
"""Évalue un SI fictif de bout en bout, sans aucun modèle de langage.

Enchaîne l'inventaire déterministe, la construction et la validation du CBOM,
le score de risque quantique (Mosca) et la comparaison à la vérité terrain,
puis écrit un résultat brut dans results/raw/.

Ce script a deux rôles :
  - l'étape d'évaluation de « make reproduce » ;
  - la référence SANS modèle de langage de l'étude d'ablation (configuration a).

Usage :
    uv run python scripts/evaluer_si.py data/si_billing_A
    uv run python scripts/evaluer_si.py data/si_billing_A -o results/raw/si_A.json
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
import time
from pathlib import Path

from pqc_copilot.cbom import construire_cbom, inventorier_si, valider_schema
from pqc_copilot.evaluation import evaluer_inventaire
from pqc_copilot.score_mosca import score_mosca


def main() -> int:
    p = argparse.ArgumentParser(
        description="Inventaire, CBOM, risque Mosca et évaluation d'un SI, sans LLM."
    )
    p.add_argument("racine", type=Path,
                   help="racine du SI (ex: data/si_billing_A)")
    p.add_argument("-o", "--sortie", type=Path, default=None,
                   help="résultat brut JSON (défaut: results/raw/<nom_si>.json)")
    p.add_argument("--nom", default=None,
                   help="nom du composant racine dans le CBOM")
    p.add_argument("--verite", type=Path, default=None,
                   help="vérité terrain (défaut: <racine>/verite_terrain.yaml)")
    p.add_argument("--cbom", type=Path, default=None,
                   help="chemin du CBOM généré (défaut: out/cbom_<nom_si>.json)")
    args = p.parse_args()

    if not args.racine.is_dir():
        print(f"Racine introuvable : {args.racine}", file=sys.stderr)
        return 2

    nom_court = args.racine.name
    nom = args.nom or f"SI {nom_court}"
    sortie = args.sortie or Path("results/raw") / f"{nom_court}.json"
    verite = args.verite or args.racine / "verite_terrain.yaml"
    chemin_cbom = args.cbom or Path("out") / f"cbom_{nom_court}.json"

    debut = time.perf_counter()

    # --- 1. Inventaire déterministe ---------------------------------------
    findings = inventorier_si(args.racine)
    duree_inventaire = time.perf_counter() - debut

    # --- 2. CBOM CycloneDX 1.6 --------------------------------------------
    cbom = construire_cbom(findings, nom_si=nom)
    try:
        valide, erreur = valider_schema(cbom)
    except ModuleNotFoundError:
        valide, erreur = None, "cyclonedx[json-validation] absent"

    chemin_cbom.parent.mkdir(parents=True, exist_ok=True)
    chemin_cbom.write_text(
        json.dumps(cbom, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # --- 3. Risque quantique (Mosca) --------------------------------------
    risque = score_mosca(findings)

    # --- 4. Évaluation contre la vérité terrain ---------------------------
    if verite.is_file():
        evaluation = evaluer_inventaire(findings, verite)
    else:
        evaluation = {"erreur": f"vérité terrain introuvable : {verite}"}

    par_type = collections.Counter(
        c["cryptoProperties"]["assetType"] for c in cbom["components"]
    )

    resultat = {
        "si": str(args.racine),
        "nom": nom,
        "verite_terrain": str(verite) if verite.is_file() else None,
        "inventaire": {
            "trouvailles": len(findings),
            "par_type": dict(sorted(par_type.items())),
            "duree_s": round(duree_inventaire, 3),
        },
        "cbom": {
            "composants": len(cbom["components"]),
            "schema_cyclonedx_1_6_valide": valide,
            "erreur": str(erreur) if (valide is not True and erreur) else None,
            "chemin": str(chemin_cbom),
        },
        "risque": risque,
        "evaluation": evaluation,
        "duree_totale_s": round(time.perf_counter() - debut, 3),
    }

    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(
        json.dumps(resultat, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    # --- Compte rendu lisible ---------------------------------------------
    statut = {True: "VALIDE", False: "INVALIDE", None: "NON VÉRIFIÉ"}[valide]
    print(f"SI            : {args.racine}")
    print(f"Trouvailles   : {len(findings)}")
    for t, n in sorted(par_type.items()):
        print(f"  - {t:<24}: {n}")
    print(f"CBOM écrit    : {chemin_cbom}")
    print(f"Schéma 1.6    : {statut}")
    if isinstance(evaluation, dict) and "erreur" not in evaluation:
        for cle, valeur in evaluation.items():
            if isinstance(valeur, (int, float, str)):
                print(f"  {cle:<24}: {valeur}")
    print(f"Résultat brut : {sortie}")
    print(f"Durée         : {resultat['duree_totale_s']} s")

    if valide is False:
        print(f"\nErreur de validation :\n{erreur}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
