#!/usr/bin/env python3
"""Capture l'environnement d'exécution dans results/ENVIRONMENT.json.

Exigence de traçabilité du sujet : « l'environnement d'exécution est capturé
automatiquement (results/ENVIRONMENT.json) ». Chaque relevé est facultatif :
si un outil est absent, la valeur vaut null plutôt que de faire échouer la
capture — un environnement incomplet reste une information utile à l'audit.

Usage :
    uv run python scripts/capturer_environnement.py
    uv run python scripts/capturer_environnement.py -o results/ENVIRONMENT.json
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def sortie_de(*commande: str, delai: int = 30, flux: str = "stdout",
              tolerer_code: bool = False) -> str | None:
    """Retourne la sortie d'une commande, ou None si indisponible.

    `flux` vaut "stdout" (défaut) ou "stderr" : certains outils écrivent leur
    version sur la sortie d'erreur. `tolerer_code` accepte un code de retour non
    nul, ce que fait notamment `ssh -V`, qui sort en 255 après s'être affiché.
    """
    if shutil.which(commande[0]) is None:
        return None
    try:
        r = subprocess.run(
            commande, capture_output=True, text=True, timeout=delai, check=False
        )
    except Exception:
        return None
    if r.returncode != 0 and not tolerer_code:
        return None
    texte = r.stderr if flux == "stderr" else r.stdout
    return texte.strip() or None


def premiere_ligne(texte: str | None) -> str | None:
    return texte.splitlines()[0].strip() if texte else None


def systeme() -> dict:
    nom = None
    chemin = Path("/etc/os-release")
    if chemin.is_file():
        for ligne in chemin.read_text(encoding="utf-8").splitlines():
            if ligne.startswith("PRETTY_NAME="):
                nom = ligne.split("=", 1)[1].strip().strip('"')
                break
    return {
        "distribution": nom,
        "noyau": platform.release(),
        "plateforme": platform.platform(),
        "architecture": platform.machine(),
    }


def materiel() -> dict:
    memoire_ko = None
    chemin = Path("/proc/meminfo")
    if chemin.is_file():
        for ligne in chemin.read_text(encoding="utf-8").splitlines():
            if ligne.startswith("MemTotal:"):
                try:
                    memoire_ko = int(ligne.split()[1])
                except (IndexError, ValueError):
                    memoire_ko = None
                break
    try:
        total, _, libre = shutil.disk_usage(".")
    except OSError:
        total = libre = None
    return {
        "processeurs_logiques": os.cpu_count(),
        "memoire_totale_go": round(memoire_ko / 1024 / 1024, 2) if memoire_ko else None,
        "disque_total_go": round(total / 1024**3, 1) if total else None,
        "disque_libre_go": round(libre / 1024**3, 1) if libre else None,
    }


def depot() -> dict:
    commit = sortie_de("git", "rev-parse", "HEAD")
    etat = sortie_de("git", "status", "--porcelain")
    etiquette = sortie_de("git", "describe", "--tags", "--always")
    return {
        "commit": commit,
        "etiquette": etiquette,
        "arbre_propre": (etat == "" or etat is None) if commit else None,
        "fichiers_modifies": len(etat.splitlines()) if etat else 0,
    }


def outils() -> dict:
    modeles = sortie_de("ollama", "list")
    return {
        "python": platform.python_version(),
        "python_complet": sys.version.replace("\n", " "),
        "uv": premiere_ligne(sortie_de("uv", "--version")),
        "openssl": premiere_ligne(sortie_de("openssl", "version")),
        # `ssh -V` ecrit sa version sur la SORTIE D'ERREUR et sort en 255.
        # Mesure du 2026-12-06 : la sonde renvoyait null alors qu'OpenSSH 10
        # etait installe. L'ancien repli rappelait la meme commande a
        # l'identique et ne pouvait donc rien rattraper. L'environnement
        # declare laissait ainsi un trou sur une exigence obligatoire (§5.6,
        # echange SSH hybride), dont la demonstration depend de cette version.
        "openssh": premiere_ligne(
            sortie_de("ssh", "-V", flux="stderr", tolerer_code=True)),
        "docker": premiere_ligne(sortie_de("docker", "--version")),
        "ollama": premiere_ligne(sortie_de("ollama", "--version")),
        "ollama_modeles": modeles.splitlines() if modeles else None,
        "git": premiere_ligne(sortie_de("git", "--version")),
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Capture l'environnement d'exécution.")
    p.add_argument("-o", "--sortie", type=Path,
                   default=Path("results/ENVIRONMENT.json"),
                   help="fichier produit (défaut: results/ENVIRONMENT.json)")
    args = p.parse_args()

    environnement = {
        "capture_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "systeme": systeme(),
        "materiel": materiel(),
        "outils": outils(),
        "depot": depot(),
    }

    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    args.sortie.write_text(
        json.dumps(environnement, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    print(f"Environnement capturé : {args.sortie}")
    print(f"  Distribution : {environnement['systeme']['distribution']}")
    print(f"  OpenSSL      : {environnement['outils']['openssl']}")
    print(f"  Mémoire      : {environnement['materiel']['memoire_totale_go']} Go")
    print(f"  Commit       : {environnement['depot']['commit']}")
    if environnement["depot"]["arbre_propre"] is False:
        print(f"  ⚠ {environnement['depot']['fichiers_modifies']} fichier(s) non committé(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
