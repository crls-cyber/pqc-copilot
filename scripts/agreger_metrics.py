#!/usr/bin/env python3
"""Agrège les résultats bruts de results/raw/ dans results/metrics.json.

Principe retenu : chaque étape de « make reproduce » écrit son résultat brut
dans results/raw/<etape>.json, et ce script est le SEUL à écrire
results/metrics.json. Toute valeur publiée reste ainsi traçable jusqu'à sa
source brute, ce que la procédure d'audit exige.

Usage :
    uv run python scripts/agreger_metrics.py
    uv run python scripts/agreger_metrics.py -i results/raw -o results/metrics.json
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

# Clés susceptibles de porter les indicateurs d'évaluation, selon le
# vocabulaire utilisé dans le module d'évaluation. La recherche est tolérante
# pour ne pas figer un nom de clé qui pourrait évoluer.
INDICATEURS = ("rappel", "recall", "precision", "précision", "f1")


def resume_evaluation(evaluation: dict) -> dict:
    """Extrait les indicateurs scalaires d'un bloc d'évaluation."""
    if not isinstance(evaluation, dict):
        return {}
    retenu = {}
    for cle, valeur in evaluation.items():
        if isinstance(valeur, (int, float)) and any(
            motif in cle.lower() for motif in INDICATEURS
        ):
            retenu[cle] = valeur
    return retenu


def construire_resume(brut: dict) -> dict:
    """Quelques chiffres de tête, pour la fiche de dépôt et le README."""
    resume: dict = {}
    for nom, contenu in brut.items():
        if not isinstance(contenu, dict):
            continue
        if "inventaire" in contenu and "cbom" in contenu:
            bloc = {
                "trouvailles": contenu["inventaire"].get("trouvailles"),
                "cbom_composants": contenu["cbom"].get("composants"),
                "cbom_valide": contenu["cbom"].get("schema_cyclonedx_1_6_valide"),
            }
            bloc.update(resume_evaluation(contenu.get("evaluation", {})))
            resume[nom] = bloc
    return resume


def main() -> int:
    p = argparse.ArgumentParser(description="Agrège results/raw/ dans metrics.json.")
    p.add_argument("-i", "--entree", type=Path, default=Path("results/raw"),
                   help="répertoire des résultats bruts (défaut: results/raw)")
    p.add_argument("-e", "--environnement", type=Path,
                   default=Path("results/ENVIRONMENT.json"),
                   help="capture d'environnement à inclure")
    p.add_argument("-o", "--sortie", type=Path, default=Path("results/metrics.json"),
                   help="fichier agrégé (défaut: results/metrics.json)")
    args = p.parse_args()

    if not args.entree.is_dir():
        print(f"Répertoire introuvable : {args.entree}")
        print("Lancer d'abord les étapes qui produisent les résultats bruts.")
        return 2

    brut: dict = {}
    sources: list[str] = []
    illisibles: list[str] = []

    for chemin in sorted(args.entree.glob("*.json")):
        try:
            brut[chemin.stem] = json.loads(chemin.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            illisibles.append(f"{chemin} ({e.__class__.__name__})")
            continue
        sources.append(str(chemin))

    if not brut:
        print(f"Aucun résultat brut exploitable dans {args.entree}.")
        return 1

    environnement = None
    if args.environnement.is_file():
        try:
            environnement = json.loads(args.environnement.read_text(encoding="utf-8"))
            sources.append(str(args.environnement))
        except (json.JSONDecodeError, OSError):
            illisibles.append(str(args.environnement))

    metrics = {
        "genere_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources": sources,
        "resume": construire_resume(brut),
        "resultats": brut,
        "environnement": environnement,
    }
    if illisibles:
        metrics["fichiers_illisibles"] = illisibles

    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    args.sortie.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    print(f"Agrégé : {args.sortie}")
    print(f"  {len(brut)} résultat(s) brut(s) : {', '.join(sorted(brut))}")
    if environnement is None:
        print("  ⚠ environnement absent — lancer « make env »")
    for nom, bloc in metrics["resume"].items():
        details = ", ".join(f"{k}={v}" for k, v in bloc.items())
        print(f"  {nom} : {details}")
    if illisibles:
        print(f"  ⚠ illisibles : {', '.join(illisibles)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
