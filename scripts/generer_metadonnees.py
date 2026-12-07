#!/usr/bin/env python3
"""Genere .zenodo.json et CITATION.cff a partir des sources de verite du depot.

Principe : aucune metadonnee n'est saisie en double. Le nom, la version, la
description et les licences sont LUS dans le depot (pyproject.toml, LICENSE,
LICENSE-docs), l'URL est lue dans la configuration git. Seules les informations
qui n'existent nulle part dans le depot -- identite de l'auteur, ORCID,
affiliation, titre de publication -- sont declarees ici, en clair, en tete de
fichier.

Le script REFUSE de produire quoi que ce soit si une verification echoue. Il ne
devine jamais une licence ni une URL.

Usage :
    python3 generer_metadonnees.py --version 1.0.0
    python3 generer_metadonnees.py --version 1.0.0 --date 2026-12-07 --force
    python3 generer_metadonnees.py --version 1.0.0 --afficher   # n'ecrit rien
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from datetime import date as Date
from pathlib import Path

# --------------------------------------------------------------------------
# Les seules valeurs declarees a la main : elles n'existent pas dans le depot.
# --------------------------------------------------------------------------

AUTEUR = {
    "nom_famille": "FERREIRA",
    "prenom": "Carlos",
    "orcid": "0009-0008-7258-7185",
    "affiliation": "Sup de Vinci",
}

TITRE = (
    "Copilote multi-agents de migration post-quantique : inventaire cryptographique (CBOM), "
    "analyse de risque et démonstrateur TLS hybride"
)

MOTS_CLES = [
    "cryptographie post-quantique",
    "post-quantum cryptography",
    "CBOM",
    "CycloneDX",
    "ML-KEM",
    "ML-DSA",
    "FIPS 203",
    "FIPS 204",
    "crypto-agilite",
    "inegalite de Mosca",
    "systeme multi-agents",
    "LangGraph",
    "Model Context Protocol",
    "science ouverte",
]

# --------------------------------------------------------------------------
# Verification des licences
# --------------------------------------------------------------------------

# Signature textuelle attendue dans un fichier de licence, par identifiant SPDX.
# Sert a CONFIRMER ce que pyproject.toml declare, jamais a le deviner.
SIGNATURES = {
    "Apache-2.0": (r"Apache\s+License", r"Version\s+2\.0"),
    "MIT": (r"MIT License",),
    "CC-BY-4.0": (r"Creative Commons Attribution 4\.0",),
    "BSD-3-Clause": (r"BSD 3-Clause",),
    "EUPL-1.2": (r"European Union Public Licence",),
}

# Identifiants de licence tels que Zenodo les attend (minuscules).
ZENODO_IDS = {
    "Apache-2.0": "apache-2.0",
    "MIT": "mit",
    "CC-BY-4.0": "cc-by-4.0",
    "BSD-3-Clause": "bsd-3-clause",
    "EUPL-1.2": "eupl-1.2",
}


class Refus(Exception):
    """Une verification a echoue : on n'ecrit rien."""


def lire_pyproject(racine: Path) -> dict:
    chemin = racine / "pyproject.toml"
    if not chemin.is_file():
        raise Refus(f"{chemin} est introuvable. Lancez le script a la racine du depot.")
    with chemin.open("rb") as f:
        return tomllib.load(f)


def licence_declaree(pyproject: dict) -> str:
    """Identifiant SPDX de la licence du CODE, tel que pyproject.toml le declare."""
    projet = pyproject.get("project", {})
    brut = projet.get("license")

    # PEP 639 : license = "Apache-2.0"
    if isinstance(brut, str) and brut.strip():
        return brut.strip()

    # Forme historique : license = { text = "Apache-2.0" } ou { file = "LICENSE" }
    if isinstance(brut, dict):
        texte = (brut.get("text") or "").strip()
        if texte:
            return texte
        if brut.get("file"):
            raise Refus(
                "pyproject.toml declare sa licence par un fichier "
                f"({brut['file']!r}) et non par un identifiant SPDX.\n"
                "Ajoutez dans [project] : license = \"Apache-2.0\"\n"
                "(ou l'identifiant reel), puis relancez."
            )

    # Dernier recours : les classifieurs.
    for classifieur in projet.get("classifiers", []):
        if classifieur.startswith("License :: OSI Approved :: Apache Software"):
            return "Apache-2.0"
        if classifieur.startswith("License :: OSI Approved :: MIT"):
            return "MIT"

    raise Refus(
        "Aucune licence trouvee dans pyproject.toml.\n"
        "Ajoutez dans la section [project] :\n"
        '    license = "Apache-2.0"\n'
        "puis relancez. Je ne devine pas une licence."
    )


def confirmer_fichier_licence(chemin: Path, spdx: str) -> None:
    """Verifie que le texte du fichier correspond bien a l'identifiant annonce."""
    if not chemin.is_file():
        raise Refus(f"{chemin.name} est introuvable alors que {spdx} est declare.")
    motifs = SIGNATURES.get(spdx)
    if motifs is None:
        raise Refus(
            f"Je ne sais pas verifier le texte de la licence {spdx}.\n"
            f"Ajoutez sa signature dans le dictionnaire SIGNATURES du script."
        )
    debut = chemin.read_text(encoding="utf-8", errors="replace")[:4000]
    manquants = [m for m in motifs if not re.search(m, debut, re.IGNORECASE)]
    if manquants:
        raise Refus(
            f"{chemin.name} ne ressemble pas au texte de {spdx} : "
            f"motif(s) absent(s) {manquants}.\n"
            "Verifiez le contenu du fichier avant de publier des metadonnees."
        )


def licence_documentation(racine: Path) -> str | None:
    """Identifiant SPDX lu dans l'en-tete de LICENSE-docs, s'il existe."""
    chemin = racine / "LICENSE-docs"
    if not chemin.is_file():
        return None
    texte = chemin.read_text(encoding="utf-8", errors="replace")[:4000]
    trouve = re.search(r"SPDX-License-Identifier:\s*([A-Za-z0-9.\-+]+)", texte)
    if not trouve:
        raise Refus(
            "LICENSE-docs existe mais ne porte pas de ligne "
            "'SPDX-License-Identifier: ...'. Ajoutez-la pour que la licence "
            "de la documentation soit lisible par machine."
        )
    spdx = trouve.group(1)
    confirmer_fichier_licence(chemin, spdx)
    return spdx


def url_depot(racine: Path, fournie: str | None) -> str:
    if fournie:
        return fournie.rstrip("/")
    try:
        sortie = subprocess.run(
            ["git", "-C", str(racine), "config", "--get", "remote.origin.url"],
            capture_output=True, text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.SubprocessError) as err:
        raise Refus(f"git injoignable ({err}). Passez --depot <URL>.") from err
    brut = sortie.stdout.strip()
    if not brut:
        raise Refus(
            "Aucun depot distant 'origin' configure. Passez --depot <URL>."
        )
    # git@github.com:crls-cyber/pqc-copilot.git -> https://github.com/crls-cyber/pqc-copilot
    ssh = re.match(r"^git@([^:]+):(.+?)(?:\.git)?$", brut)
    if ssh:
        return f"https://{ssh.group(1)}/{ssh.group(2)}"
    return re.sub(r"\.git$", "", brut)


def url_pages(url: str) -> str | None:
    """URL GitHub Pages deduite d'une URL de depot GitHub."""
    trouve = re.match(r"^https://github\.com/([^/]+)/([^/]+)$", url)
    if not trouve:
        return None
    return f"https://{trouve.group(1)}.github.io/{trouve.group(2)}/"


# --------------------------------------------------------------------------
# Redaction des deux fichiers
# --------------------------------------------------------------------------

def description_html(licence_code: str, licence_docs: str | None) -> str:
    phrase_licences = f"Le code source est publie sous licence {licence_code}"
    if licence_docs:
        phrase_licences += (
            f", la documentation, les jeux de donnees et les resultats sous {licence_docs}"
        )
    phrase_licences += "."

    phrase_licences_en = f"Source code is released under {licence_code}"
    if licence_docs:
        phrase_licences_en += (
            f"; documentation, datasets and results under {licence_docs}"
        )
    phrase_licences_en += "."

    return (
        "<p><strong>Resume.</strong> Copilote multi-agents destine a preparer la "
        "migration d'un systeme d'information vers la cryptographie post-quantique. "
        "Le systeme inventorie les actifs cryptographiques d'un parc, produit un "
        "CBOM au format CycloneDX 1.6, evalue l'urgence de migration par "
        "l'inegalite de Mosca et propose un plan de migration en trois vagues vers "
        "les standards FIPS 203 (ML-KEM), FIPS 204 (ML-DSA) et FIPS 205 (SLH-DSA). "
        "Les agents s'appuient sur des modeles de langue executes localement, sans "
        "appel a une interface applicative externe, et sur un corpus documentaire "
        "interroge par recherche augmentee.</p>"
        "<p><strong>Reproductibilite.</strong> L'integralite de la partie "
        "deterministe se rejoue par une commande unique depuis un clone vierge. "
        "Le depot publie l'environnement d'execution fige, les resultats bruts, les "
        "traces d'execution des agents, un modele de menace STRIDE, une carte "
        "systeme et une declaration d'usage de l'assistance par intelligence "
        "artificielle. L'evaluation porte sur deux systemes d'information "
        "synthetiques dotes d'une verite terrain, completee par une campagne "
        "d'ablation comparant quatre configurations.</p>"
        f"<p>{phrase_licences}</p>"
        "<hr>"
        "<p><strong>Abstract.</strong> A multi-agent copilot for planning the "
        "migration of an information system to post-quantum cryptography. The "
        "system inventories cryptographic assets, emits a CycloneDX 1.6 CBOM, "
        "assesses migration urgency through Mosca's inequality and proposes a "
        "three-wave migration plan towards FIPS 203 (ML-KEM), FIPS 204 (ML-DSA) "
        "and FIPS 205 (SLH-DSA). Agents run on locally hosted language models, "
        "with no external API call, over a retrieval-augmented standards corpus. "
        "The deterministic part replays from a pristine clone with a single "
        "command; the repository publishes the frozen environment, raw results, "
        "agent traces, a STRIDE threat model, a system card and an AI-usage "
        "statement.</p>"
        f"<p>{phrase_licences_en}</p>"
    )


def construire_zenodo(
    *, version: str, licence_code: str, licence_docs: str | None,
    depot: str, pages: str | None,
) -> dict:
    if licence_code not in ZENODO_IDS:
        raise Refus(
            f"Je ne connais pas l'identifiant Zenodo de la licence {licence_code}.\n"
            "Ajoutez-le dans le dictionnaire ZENODO_IDS du script."
        )

    identifiants = [
        {"identifier": depot, "relation": "isSupplementTo", "scheme": "url"},
    ]
    if pages:
        identifiants.append(
            {"identifier": pages, "relation": "isDocumentedBy", "scheme": "url"}
        )

    return {
        "title": TITRE,
        "description": description_html(licence_code, licence_docs),
        "upload_type": "software",
        "access_right": "open",
        # Zenodo n'accepte qu'UNE licence : on declare celle du code, la licence
        # de la documentation est enoncee dans la description ci-dessus.
        "license": ZENODO_IDS[licence_code],
        "version": version,
        "language": "fra",
        "creators": [
            {
                "name": f"{AUTEUR['nom_famille']}, {AUTEUR['prenom']}",
                "affiliation": AUTEUR["affiliation"],
                "orcid": AUTEUR["orcid"],
            }
        ],
        "keywords": MOTS_CLES,
        "related_identifiers": identifiants,
    }


def echapper_yaml(valeur: str) -> str:
    """Guillemets doubles YAML : seuls \\ et \" doivent etre echappes."""
    return valeur.replace("\\", "\\\\").replace('"', '\\"')


def construire_cff(
    *, version: str, jour: str, licence_code: str, licence_docs: str | None,
    depot: str, pages: str | None, resume: str,
) -> str:
    licences = [licence_code] + ([licence_docs] if licence_docs else [])

    lignes = [
        "# Fichier de citation lisible par machine (Citation File Format 1.2.0).",
        "# Genere par generer_metadonnees.py -- ne pas editer a la main :",
        "# corrigez la source (pyproject.toml, LICENSE, LICENSE-docs) et relancez.",
        "cff-version: 1.2.0",
        'message: "Si vous utilisez ce logiciel, merci de le citer comme suit."',
        "type: software",
        f'title: "{echapper_yaml(TITRE)}"',
        f'version: "{echapper_yaml(version)}"',
        f"date-released: {jour}",
        f'abstract: "{echapper_yaml(resume)}"',
        "authors:",
        f"  - family-names: \"{echapper_yaml(AUTEUR['nom_famille'])}\"",
        f"    given-names: \"{echapper_yaml(AUTEUR['prenom'])}\"",
        f"    orcid: \"https://orcid.org/{AUTEUR['orcid']}\"",
        f"    affiliation: \"{echapper_yaml(AUTEUR['affiliation'])}\"",
        "license:",
    ]
    lignes += [f"  - {spdx}" for spdx in licences]
    lignes.append(f'repository-code: "{echapper_yaml(depot)}"')
    if pages:
        lignes.append(f'url: "{echapper_yaml(pages)}"')
    lignes.append("keywords:")
    lignes += [f'  - "{echapper_yaml(mot)}"' for mot in MOTS_CLES]
    return "\n".join(lignes) + "\n"


RESUME_COURT = (
    "Copilote multi-agents pour la migration d'un systeme d'information vers la "
    "cryptographie post-quantique : inventaire des actifs cryptographiques, CBOM "
    "CycloneDX 1.6, evaluation de l'urgence par l'inegalite de Mosca et plan de "
    "migration en trois vagues vers FIPS 203, 204 et 205. Modeles de langue "
    "executes localement ; partie deterministe entierement reproductible."
)


# --------------------------------------------------------------------------

def ecrire(chemin: Path, contenu: str, force: bool) -> str:
    if chemin.exists():
        if chemin.read_text(encoding="utf-8") == contenu:
            return "inchange"
        if not force:
            raise Refus(
                f"{chemin.name} existe deja avec un contenu different.\n"
                "Relancez avec --force pour le remplacer, apres avoir verifie "
                "ce qui change (git diff)."
            )
        chemin.write_text(contenu, encoding="utf-8")
        return "remplace"
    chemin.write_text(contenu, encoding="utf-8")
    return "cree"


def main() -> int:
    analyseur = argparse.ArgumentParser(
        description="Genere .zenodo.json et CITATION.cff depuis les sources du depot."
    )
    analyseur.add_argument("--version", required=True,
                           help="version de la release, par exemple 1.0.0")
    analyseur.add_argument("--date", default=Date.today().isoformat(),
                           help="date de publication AAAA-MM-JJ (defaut : aujourd'hui)")
    analyseur.add_argument("--racine", default=".", help="racine du depot")
    analyseur.add_argument("--depot", default=None,
                           help="URL du depot si git ne la fournit pas")
    analyseur.add_argument("--titre", default=None, help="remplace le titre par defaut")
    analyseur.add_argument("--force", action="store_true",
                           help="autorise le remplacement de fichiers existants")
    analyseur.add_argument("--afficher", action="store_true",
                           help="affiche les deux fichiers sans rien ecrire")
    args = analyseur.parse_args()

    global TITRE
    if args.titre:
        TITRE = args.titre

    racine = Path(args.racine).resolve()

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        print(f"Date invalide : {args.date!r} (attendu AAAA-MM-JJ)", file=sys.stderr)
        return 2
    version = args.version.lstrip("vV")

    try:
        pyproject = lire_pyproject(racine)
        licence_code = licence_declaree(pyproject)
        confirmer_fichier_licence(racine / "LICENSE", licence_code)
        licence_docs = licence_documentation(racine)
        depot = url_depot(racine, args.depot)
        pages = url_pages(depot)

        zenodo = construire_zenodo(
            version=version, licence_code=licence_code, licence_docs=licence_docs,
            depot=depot, pages=pages,
        )
        cff = construire_cff(
            version=version, jour=args.date, licence_code=licence_code,
            licence_docs=licence_docs, depot=depot, pages=pages,
            resume=RESUME_COURT,
        )
    except Refus as refus:
        print("ARRET : rien n'a ete ecrit.\n", file=sys.stderr)
        print(str(refus), file=sys.stderr)
        return 1

    texte_zenodo = json.dumps(zenodo, indent=2, ensure_ascii=False) + "\n"

    print("Lu dans le depot :")
    print(f"  licence du code          : {licence_code}  (confirmee dans LICENSE)")
    print(f"  licence de la doc        : {licence_docs or '(aucun LICENSE-docs)'}"
          + ("  (confirmee dans LICENSE-docs)" if licence_docs else ""))
    print(f"  depot                    : {depot}")
    print(f"  pages                    : {pages or '(non deductible)'}")
    print(f"  version / date           : {version} / {args.date}")
    print(f"  licence declaree a Zenodo: {zenodo['license']}  (Zenodo n'en accepte qu'une)")
    print()

    if args.afficher:
        print("--- .zenodo.json " + "-" * 50)
        print(texte_zenodo, end="")
        print("--- CITATION.cff " + "-" * 50)
        print(cff, end="")
        print("-" * 67)
        print("\n--afficher : aucun fichier ecrit.")
        return 0

    for chemin, contenu in (
        (racine / ".zenodo.json", texte_zenodo),
        (racine / "CITATION.cff", cff),
    ):
        try:
            etat = ecrire(chemin, contenu, args.force)
        except Refus as refus:
            print(f"ARRET sur {chemin.name}.\n", file=sys.stderr)
            print(str(refus), file=sys.stderr)
            return 1
        print(f"  {chemin.name} : {etat}")

    print("\nRelire avant de committer :  git diff -- .zenodo.json CITATION.cff")
    return 0


if __name__ == "__main__":
    sys.exit(main())
