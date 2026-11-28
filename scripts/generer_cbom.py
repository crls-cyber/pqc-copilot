#!/usr/bin/env python3
"""Génère le CBOM CycloneDX 1.6 d'un SI fictif et le valide.

Usage :
    uv run python scripts/generer_cbom.py data/si_billing_A
    uv run python scripts/generer_cbom.py data/si_billing_A -o out/cbom.json
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

from pqc_copilot.cbom import construire_cbom, inventorier_si, valider_schema


def main() -> int:
    p = argparse.ArgumentParser(description="Génère et valide le CBOM d'un SI.")
    p.add_argument("racine", type=Path, help="racine du SI (ex: data/si_billing_A)")
    p.add_argument("-o", "--sortie", type=Path, default=Path("out/cbom.json"),
                   help="chemin du CBOM généré (défaut: out/cbom.json)")
    p.add_argument("--nom", default="SI billing (variante A)",
                   help="nom du composant racine dans les métadonnées")
    args = p.parse_args()

    if not args.racine.is_dir():
        print(f"Racine introuvable : {args.racine}", file=sys.stderr)
        return 2

    findings = inventorier_si(args.racine)
    cbom = construire_cbom(findings, nom_si=args.nom)

    try:
        valide, erreur = valider_schema(cbom)
    except ModuleNotFoundError:
        valide, erreur = None, "cyclonedx[json-validation] absent"

    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    args.sortie.write_text(json.dumps(cbom, indent=2, ensure_ascii=False), encoding="utf-8")

    par_type = collections.Counter(
        c["cryptoProperties"]["assetType"] for c in cbom["components"]
    )
    statut = {True: "VALIDE", False: "INVALIDE", None: "NON VÉRIFIÉ"}[valide]

    print(f"SI          : {args.racine}")
    print(f"Actifs      : {len(cbom['components'])}")
    for t, n in sorted(par_type.items()):
        print(f"  - {t:<24}: {n}")
    print(f"CBOM écrit  : {args.sortie}")
    print(f"Schéma 1.6  : {statut}")
    if valide is False:
        print(f"\nErreur de validation :\n{erreur}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
