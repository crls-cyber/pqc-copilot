#!/usr/bin/env python3
"""Répète la mesure du démonstrateur PQC et publie moyenne et écart type.

Le sujet impose que « toute mesure qui dépend du modèle est répétée au moins
trois fois et rapportée sous forme de moyenne et d'écart type ». La même
exigence vaut ici pour une autre raison : sur une machine virtualisée, les
débits de poignée de main et les temps par opération varient fortement d'une
exécution à l'autre, alors que les tailles, elles, sont strictement
déterministes.

Ce script lance bench_pqc N fois, parcourt l'arbre des résultats et traite
chaque feuille automatiquement :
  - valeur identique sur toutes les répétitions -> publiée telle quelle ;
  - valeur numérique variable -> moyenne, écart type, min, max, n et
    amplitude relative.

Le tri est fait par comparaison, et non par une liste de clés écrite à la
main : une mesure ajoutée plus tard à bench_pqc sera traitée sans modifier
ce script.

Usage :
    uv run python scripts/repeter_bench.py
    uv run python scripts/repeter_bench.py -n 3 -d 10 -o results/raw/bench_pqc.json
"""
from __future__ import annotations

import argparse
import json
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from pqc_copilot.outils.bench_pqc import bench_pqc

# Au-delà de ce seuil d'amplitude relative, la mesure est signalée comme
# dispersée dans le compte rendu : utile pour fixer les tolérances d'AUDIT.md.
SEUIL_DISPERSION_PCT = 5.0


def est_nombre(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def agreger(valeurs: list):
    """Agrège N valeurs parallèles issues de N répétitions."""
    premier = valeurs[0]

    if isinstance(premier, dict):
        agrege = {}
        for cle in premier:
            presentes = [v[cle] for v in valeurs if isinstance(v, dict) and cle in v]
            if presentes:
                agrege[cle] = agreger(presentes)
        return agrege

    if all(est_nombre(v) for v in valeurs):
        if len(set(valeurs)) == 1:
            return premier  # déterministe : on publie la valeur brute
        moyenne = statistics.fmean(valeurs)
        ecart = statistics.stdev(valeurs) if len(valeurs) > 1 else 0.0
        amplitude = (max(valeurs) - min(valeurs)) / abs(moyenne) * 100 if moyenne else None
        return {
            "moyenne": round(moyenne, 3),
            "ecart_type": round(ecart, 3),
            "min": min(valeurs),
            "max": max(valeurs),
            "n": len(valeurs),
            "amplitude_pct": round(amplitude, 1) if amplitude is not None else None,
        }

    if all(v == premier for v in valeurs):
        return premier
    return {"valeurs_divergentes": valeurs}


def parcourir_dispersees(noeud, chemin: str = "") -> list[tuple[str, dict]]:
    """Liste les feuilles agrégées dont l'amplitude dépasse le seuil."""
    trouvees = []
    if isinstance(noeud, dict):
        if "amplitude_pct" in noeud and "moyenne" in noeud:
            if (noeud["amplitude_pct"] or 0) >= SEUIL_DISPERSION_PCT:
                trouvees.append((chemin, noeud))
            return trouvees
        for cle, valeur in noeud.items():
            sous = f"{chemin}.{cle}" if chemin else str(cle)
            trouvees.extend(parcourir_dispersees(valeur, sous))
    return trouvees


def main() -> int:
    p = argparse.ArgumentParser(
        description="Répète bench_pqc et publie moyenne et écart type."
    )
    p.add_argument("-n", "--repetitions", type=int, default=3,
                   help="nombre de répétitions (défaut: 3, minimum exigé par le sujet)")
    p.add_argument("-d", "--duree", type=int, default=10,
                   help="durée de mesure par configuration, en secondes (défaut: 10)")
    p.add_argument("-o", "--sortie", type=Path,
                   default=Path("results/raw/bench_pqc.json"),
                   help="résultat agrégé (défaut: results/raw/bench_pqc.json)")
    p.add_argument("--garder-brutes", action="store_true",
                   help="conserver chaque répétition dans le fichier produit")
    args = p.parse_args()

    if args.repetitions < 1:
        print("Le nombre de répétitions doit valoir au moins 1.")
        return 2

    mesures = []
    debut = time.perf_counter()

    with tempfile.TemporaryDirectory(prefix="bench_pqc_") as travail:
        for i in range(1, args.repetitions + 1):
            print(f"--- répétition {i}/{args.repetitions} "
                  f"(durée {args.duree} s par configuration) ---", flush=True)
            provisoire = Path(travail) / f"rep_{i}.json"
            mesures.append(bench_pqc(duree=args.duree, sortie=str(provisoire)))

    duree_totale = time.perf_counter() - debut

    resultat = {
        "mesure_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repetitions": args.repetitions,
        "duree_s_par_configuration": args.duree,
        "duree_totale_s": round(duree_totale, 1),
        "agrege": agreger(mesures),
    }
    if args.garder_brutes:
        resultat["mesures_brutes"] = mesures

    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    args.sortie.write_text(
        json.dumps(resultat, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    # --- Compte rendu -----------------------------------------------------
    dispersees = parcourir_dispersees(resultat["agrege"])
    print()
    print(f"Agrégé sur {args.repetitions} répétition(s) en {duree_totale:.0f} s "
          f"-> {args.sortie}")
    if not dispersees:
        print(f"Aucune mesure au-dessus de {SEUIL_DISPERSION_PCT} % d'amplitude.")
    else:
        print(f"Mesures dispersées (amplitude >= {SEUIL_DISPERSION_PCT} %), "
              f"par amplitude décroissante :")
        dispersees.sort(key=lambda t: t[1]["amplitude_pct"] or 0, reverse=True)
        for chemin, bloc in dispersees:
            print(f"  {chemin:<52} moy={bloc['moyenne']:>12} "
                  f"σ={bloc['ecart_type']:>10}  amplitude={bloc['amplitude_pct']:>6} %")
        print()
        print("Ces écarts fixent les tolérances à déclarer dans AUDIT.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
