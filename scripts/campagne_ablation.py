#!/usr/bin/env python3
"""Étude d'ablation : trois configurations, N répétitions, une seule grille.

Exigence §6.2 du sujet : « Trois configurations sont comparées : (a) une
référence sans modèle de langage (outils et heuristique codée en dur) ; (b) le
système avec un modèle exécutable sur 8 Go de mémoire ; (c) le système avec un
second modèle de taille différente. La conclusion porte explicitement sur
l'apport mesuré des agents. »

Les trois configurations produisent le même artefact — un plan de migration en
vagues — et sont notées par la **même** grille, dont les critères sont tirés des
mots du sujet (§5.4 : priorités, effort estimé, dépendances ; rôle de
l'Architecte : plan priorisé appuyé sur les standards indexés). C'est cette
symétrie qui permet de conclure sur l'apport des agents : la référence (a) ne
bénéficie d'aucune indulgence.

Une quatrième configuration (d) est ajoutée au-delà des trois exigées. Le sujet
en impose trois, il n'en interdit pas une quatrième, et son §10 fait de la
« comparaison de deux modèles locaux sur la qualité du plan de migration » un
prolongement crédité. Aucune configuration n'est écartée : une qui échoue est
rapportée comme telle, avec son nombre d'échecs, ce qu'exige le §7.

La campagne est **reprenable** : une exécution dont le fichier de résultat
existe déjà est relue, et non rejouée. Sur plusieurs heures de calcul, c'est ce
qui permet de relancer après une interruption sans tout refaire.

Corrigé le 2026-12-06. La branche de reprise appelait la fonction d'exécution :
elle annonçait « déjà fait, repris depuis… » puis relançait le sous-processus.
La propriété affirmée ci-dessus était donc fausse depuis l'origine, et trois
répétitions de la configuration (b) ont été refaites pour rien ce jour-là.

Usage :
    uv run python scripts/campagne_ablation.py
    uv run python scripts/campagne_ablation.py --repetitions 3 --configs a,b,c
    nohup uv run python scripts/campagne_ablation.py > /tmp/ablation.log 2>&1 &
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from pqc_copilot.agents.base import CONFIG_DEFAUT, charger_config
from pqc_copilot.cbom import construire_cbom, inventorier_si, valider_schema
from pqc_copilot.etat import PlanMigration, Vague
from pqc_copilot.score_mosca import score_mosca

SI_DEFAUT = "data/si_billing_A"
DOSSIER_DEFAUT = "results/ablation"
TRACES_DEFAUT = "traces/ablation"
SORTIE_DEFAUT = "results/raw/ablation.json"
STANDARDS = Path("data/standards")
TIMEOUT_EXEC = 5400  # s : une exécution avec modèle dure ~30 min, on borne large

RANG_PRIORITE = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}

CRITERES = {
    "trois_vagues": "Trois vagues présentes et renseignées",
    "priorites_coherentes": "Vagues ordonnées de la priorité la plus urgente à la moins urgente",
    "effort_renseigne": "Effort estimé strictement positif sur chaque vague",
    "dependances_explicites": "Dépendances renseignées sur les vagues 2 et suivantes",
    "standard_renseigne": "Champ « standard » rempli sur chaque vague",
    "standard_verifiable": "La référence citée désigne un document et une page réels",
    "couverture_p0_p1": "Part des actifs P0 et P1 placés dans une vague",
}


# ===========================================================================
# Lecture tolérante des structures produites par les outils
# ===========================================================================

def actifs_evalues(risque: dict | None) -> list[dict]:
    """Extrait la liste par actif du retour de score_mosca, sans figer sa clé."""
    if not isinstance(risque, dict):
        return []
    for cle in ("actifs", "details", "par_actif", "resultats", "evaluations"):
        v = risque.get(cle)
        if isinstance(v, list) and v and isinstance(v[0], dict):
            return v
    for v in risque.values():
        if isinstance(v, list) and v and isinstance(v[0], dict) and "priorite" in v[0]:
            return v
    return []


def emplacement_de(actif: dict) -> str:
    for cle in ("emplacement", "ressource", "chemin", "fichier"):
        if isinstance(actif.get(cle), str):
            return actif[cle]
    return ""


def normaliser(texte: str) -> str:
    return " ".join(str(texte).lower().split())


# ===========================================================================
# Grille de notation, commune aux trois configurations
# ===========================================================================

_PAGES_CACHE: dict[str, int | None] = {}


def nombre_de_pages(nom_pdf: str) -> int | None:
    """Nombre de pages d'un standard du corpus, ou None s'il est indisponible."""
    if nom_pdf in _PAGES_CACHE:
        return _PAGES_CACHE[nom_pdf]
    chemin = STANDARDS / nom_pdf
    n: int | None = None
    if chemin.is_file():
        try:
            from pypdf import PdfReader
            n = len(PdfReader(str(chemin)).pages)
        except Exception:
            n = None
    _PAGES_CACHE[nom_pdf] = n
    return n


def reference_verifiable(reference: str) -> bool | None:
    """La référence « source p.N » désigne-t-elle un document et une page réels ?

    Renvoie None quand le corpus n'est pas disponible localement : on ne peut
    alors ni confirmer ni infirmer, et le critère est écarté du calcul.
    """
    m = re.search(r"([\w\-.]+\.pdf)\s*p\.?\s*(\d+)", reference or "", re.IGNORECASE)
    if not m:
        return False
    nom, page = m.group(1), int(m.group(2))
    if not STANDARDS.is_dir():
        return None
    reels = {p.name.lower(): p.name for p in STANDARDS.glob("*.pdf")}
    if nom.lower() not in reels:
        return False
    total = nombre_de_pages(reels[nom.lower()])
    if total is None:
        return None
    return 1 <= page <= total


MOTIF_VAGUE = re.compile(r"\bvague\s*n?[°o]?\s*(\d+)\b", re.IGNORECASE)


def designe_une_vague(dependance: str, vagues: list) -> bool:
    """La dependance reference-t-elle une autre vague du plan ?

    Deux formes acceptees : une mention explicite (« Vague 2 », « vague n°2 »)
    ou la reprise de l'intitule d'une vague. Une phrase d'action qui ne designe
    rien ne compte pas -- le critere s'intitule « dependances EXPLICITES ».

    Mesure du 2026-12-06 : qwen3:0.6b remplissait ce champ avec « Verifier les
    cles asymetriques post-quantiques (ML-DSA) dans les systemes actuels. »,
    ce qui valait 1,0 sur l'ancien test de simple non-vacuite.
    """
    texte = normaliser(dependance)
    if not texte:
        return False
    trouve = MOTIF_VAGUE.search(texte)
    if trouve:
        numero = int(trouve.group(1))
        if 1 <= numero <= max((v.numero for v in vagues), default=0):
            return True
    for v in vagues:
        intitule = normaliser(v.intitule or "")
        if len(intitule) >= 8 and intitule in texte:
            return True
    return False


# Les deux criteres qui jugent le CONTENU du plan ; les autres jugent sa forme.
# Publies separement : une moyenne unique laisse la forme compenser le fond.
CRITERES_DE_FOND = ("couverture_p0_p1", "standard_verifiable")


def sous_scores(notes: dict) -> tuple[float | None, float | None]:
    """(score de forme, score de fond) en pourcentage, ou None si non evaluable."""
    fond = [v for c, v in notes.items() if c in CRITERES_DE_FOND and v is not None]
    forme = [v for c, v in notes.items() if c not in CRITERES_DE_FOND and v is not None]
    return (
        round(100 * sum(forme) / len(forme), 1) if forme else None,
        round(100 * sum(fond) / len(fond), 1) if fond else None,
    )


def noter_plan(plan: PlanMigration | None, risque: dict | None) -> dict:
    """Note un plan de migration selon la grille, indépendamment de son auteur."""
    notes: dict[str, float | None] = {}
    vagues = sorted(plan.vagues, key=lambda v: v.numero) if plan and plan.vagues else []

    # 1. Trois vagues présentes et renseignées
    #
    # « Trois » vient du sujet (Projet 7, §5, exigence 4 : « Feuille de route en
    # trois vagues »), pas d'une preference : s'en ecarter doit couter. L'ancienne
    # formule len(completes)/3 valait 1,333 pour quatre vagues, soit plus que le
    # maximum du critere -- le score global pouvait depasser 100 %, au benefice
    # systematique des configurations avec modele. La penalite est maintenant
    # symetrique (deux vagues coutent autant que quatre) et bornee a [0, 1].
    #
    # Une vague doit en outre nommer AU MOINS UN ACTIF pour etre dite renseignee :
    # une feuille de route qui ne migre rien n'est pas une feuille de route. Ce
    # point est un choix de conception, declare dans SYSTEM_CARD.md.
    completes = [v for v in vagues
                 if (v.intitule or "").strip()
                 and (v.action or "").strip()
                 and (v.actifs or [])]
    notes["trois_vagues"] = max(0.0, 1.0 - abs(len(completes) - 3) / 3)

    if not vagues:
        for cle in CRITERES:
            notes.setdefault(cle, 0.0)
        return {"criteres": notes, "score_pct": 0.0,
                "score_forme_pct": 0.0, "score_fond_pct": 0.0, "vagues": 0}

    # 2. Priorités ordonnées de la plus urgente à la moins urgente
    rangs = [RANG_PRIORITE.get(str(v.priorite).upper().strip(), 9) for v in vagues]
    notes["priorites_coherentes"] = 1.0 if all(
        a <= b for a, b in zip(rangs, rangs[1:])) and 9 not in rangs else 0.0

    # 3. Effort estimé
    notes["effort_renseigne"] = sum(1 for v in vagues if v.effort_jours > 0) / len(vagues)

    # 4. Dépendances, attendues à partir de la deuxième vague
    #
    # Le test portait sur la simple non-vacuite de la liste, ce qui recompensait
    # un contenu arbitraire. Une dependance doit desormais designer une autre
    # vague (voir designe_une_vague).
    suivantes = [v for v in vagues if v.numero > 1]
    notes["dependances_explicites"] = (
        sum(1 for v in suivantes
            if any(designe_une_vague(d, vagues) for d in (v.dependances or [])))
        / len(suivantes) if suivantes else 0.0)

    # 5. Champ standard rempli
    sourcees = [v for v in vagues if (v.standard or "").strip()]
    notes["standard_renseigne"] = len(sourcees) / len(vagues)

    # 6. Référence réellement vérifiable
    if not sourcees:
        notes["standard_verifiable"] = 0.0
    else:
        verdicts = [reference_verifiable(v.standard or "") for v in sourcees]
        evaluables = [v for v in verdicts if v is not None]
        notes["standard_verifiable"] = (
            sum(1 for v in evaluables if v) / len(evaluables) if evaluables else None)

    # 7. Couverture des actifs P0 et P1
    urgents = [a for a in actifs_evalues(risque)
               if str(a.get("priorite", "")).upper() in ("P0", "P1")]
    if not urgents:
        notes["couverture_p0_p1"] = None
    else:
        cites = [normaliser(x) for v in vagues for x in (v.actifs or [])]
        texte_cites = " | ".join(cites)
        couverts = 0
        for a in urgents:
            e = normaliser(emplacement_de(a))
            if not e:
                continue
            fichier = e.split(" ")[0]
            if e in texte_cites or (len(fichier) > 4 and fichier in texte_cites):
                couverts += 1
        notes["couverture_p0_p1"] = couverts / len(urgents)

    retenues = [v for v in notes.values() if v is not None]
    forme, fond = sous_scores(notes)
    return {
        "criteres": notes,
        "score_pct": round(100 * sum(retenues) / len(retenues), 1) if retenues else 0.0,
        "score_forme_pct": forme,
        "score_fond_pct": fond,
        "vagues": len(vagues),
    }


# ===========================================================================
# Configuration (a) : aucun modèle de langage
# ===========================================================================

COEF_EFFORT = {1: 2.0, 2: 1.0, 3: 0.5}  # jours-homme par actif, déclaré et fixe


def plan_heuristique(risque: dict) -> PlanMigration:
    """Plan construit par une règle fixe à partir des priorités Mosca.

    Aucune intelligence : P0 en vague 1, P1 en vague 2, P2 et P3 en vague 3 ;
    l'effort est proportionnel au nombre d'actifs selon un coefficient déclaré ;
    les dépendances enchaînent les vagues. Le champ « standard » reste vide :
    sourcer une recommandation sur un passage de standard suppose une recherche
    sémantique, donc un modèle — c'est précisément ce que la référence n'a pas.
    """
    groupes = {1: [], 2: [], 3: []}
    for a in actifs_evalues(risque):
        p = str(a.get("priorite", "")).upper()
        cible = 1 if p == "P0" else 2 if p == "P1" else 3
        groupes[cible].append(emplacement_de(a))

    libelles = {
        1: ("Retrait des primitives cassées", "P0",
            "Remplacer les primitives classiquement cassées ou les secrets exposés."),
        2: ("Migration post-quantique des asymétriques", "P1",
            "Basculer les échanges vers ML-KEM-768 et les signatures vers ML-DSA-65."),
        3: ("Modernisation et surveillance", "P2",
            "Moderniser les primitives dépréciées et surveiller les actifs robustes."),
    }

    vagues = []
    for n in (1, 2, 3):
        actifs = [x for x in groupes[n] if x]
        intitule, priorite, action = libelles[n]
        vagues.append(Vague(
            numero=n,
            intitule=intitule,
            priorite=priorite,
            actifs=actifs,
            action=action,
            justification=f"Règle fixe : {len(actifs)} actif(s) de priorité {priorite}.",
            standard=None,
            effort_jours=max(1, math.ceil(len(actifs) * COEF_EFFORT[n])) if actifs else 0,
            dependances=[] if n == 1 else [f"Vague {n - 1}"],
        ))

    total = sum(len(g) for g in groupes.values())
    return PlanMigration(
        synthese=(f"Plan produit sans modèle de langage : {total} actifs répartis en trois "
                  "vagues selon leur priorité Mosca, effort proportionnel au volume."),
        vagues=vagues,
    )


def executer_sans_llm(si: str) -> dict:
    """Pipeline déterministe complet, sans le moindre appel à un modèle."""
    depart = time.perf_counter()
    findings = inventorier_si(si)
    cbom = construire_cbom(findings, nom_si=f"SI {Path(si).name}")
    try:
        valide, _ = valider_schema(cbom)
    except ModuleNotFoundError:
        valide = None
    risque = score_mosca(findings)
    plan = plan_heuristique(risque)
    return {
        "duree_s": round(time.perf_counter() - depart, 2),
        "trouvailles": len(findings),
        "cbom_valide": valide,
        "risque": risque,
        "plan": plan,
        "verdict_realisable": None,  # le Démonstrateur est un agent : la référence n'en a pas
        "iterations": 0,
        "echec": None,
    }


# ===========================================================================
# Configurations (b) et (c) : le copilote, modèle surchargé
# ===========================================================================

def executer_avec_llm(si: str, modele: str, sortie: Path, traces: Path) -> dict:
    """Lance une exécution unitaire du copilote dans un sous-processus."""
    sortie.parent.mkdir(parents=True, exist_ok=True)
    traces.parent.mkdir(parents=True, exist_ok=True)
    commande = [sys.executable, "scripts/run_audit.py", "--auto",
                "--si", si, "--modele", modele,
                "--sortie", str(sortie), "--traces", str(traces)]
    depart = time.perf_counter()
    try:
        proc = subprocess.run(commande, capture_output=True, text=True, timeout=TIMEOUT_EXEC)
        echec = None if proc.returncode == 0 else (
            (proc.stderr or proc.stdout or "").strip().splitlines()[-1:] or ["code non nul"])[0]
    except subprocess.TimeoutExpired:
        echec = f"dépassement de {TIMEOUT_EXEC} s"
    duree = round(time.perf_counter() - depart, 1)

    if not sortie.is_file():
        return {"duree_s": duree, "trouvailles": 0, "cbom_valide": None, "risque": None,
                "plan": None, "verdict_realisable": None, "iterations": 0,
                "echec": echec or "aucun fichier de résultat produit"}

    return lire_resultat(sortie, duree, echec)


def lire_resultat(sortie: Path, duree: float | None, echec: str | None) -> dict:
    """Interprete un fichier de resultat deja produit par run_audit.py.

    Extraite d'executer_avec_llm le 2026-12-06, pour que la reprise dispose de
    l'interpretation SANS le lancement du sous-processus. La branche de reprise
    appelait jusque-la executer_avec_llm, c'est-a-dire exactement la fonction de
    la branche d'execution : elle annoncait une reprise et refaisait le calcul.

    `duree` est le repli employe quand le fichier ne porte pas sa propre mesure.
    La reprise passe None, ce qui permet a l'appelant de refuser une reprise sans
    duree plutot que d'injecter un zero dans la moyenne des durees.
    """
    brut = json.loads(sortie.read_text(encoding="utf-8"))
    etat = brut.get("resultat", brut)
    plan_brut = etat.get("plan")
    # Un plan de repli porte zero vague, ce que le schema interdit depuis le
    # 2026-12-07. Une relecture qui echoue signale donc un plan inexploitable, et
    # non une erreur de lecture : le controle ci-dessous le comptera comme echec.
    try:
        plan = PlanMigration(**plan_brut) if isinstance(plan_brut, dict) else None
    except Exception:
        plan = None
    # Un sous-processus peut sortir avec le code 0 tout en ayant produit le plan de
    # repli de l'Architecte (zero vague). Mesure du 2026-12-06 : une telle
    # execution etait comptee « ok », et son 0,0 % serait entre dans la moyenne --
    # ce qui aurait fait conclure a tort que les agents font moins bien qu'une
    # heuristique. Un plan sans vague est un echec de mesure, pas une mesure.
    if echec is None and (plan is None or not plan.vagues):
        echec = "plan vide : repli de l'Architecte apres echec de generation"
    verdict = etat.get("verdict") or {}
    return {
        "duree_s": brut.get("execution", {}).get("duree_s", duree),
        "trouvailles": len(etat.get("findings") or []),
        "cbom_valide": etat.get("cbom_valide"),
        "risque": etat.get("analyse_risque"),
        "plan": plan,
        "verdict_realisable": verdict.get("plan_realisable") if isinstance(verdict, dict) else None,
        "iterations": etat.get("iterations", 0),
        "echec": echec,
    }


# ===========================================================================
# Agrégation
# ===========================================================================

def agreger(valeurs: list[float | None]) -> dict | None:
    retenues = [v for v in valeurs if isinstance(v, (int, float))]
    if not retenues:
        return None
    moyenne = statistics.fmean(retenues)
    return {
        "moyenne": round(moyenne, 2),
        "ecart_type": round(statistics.stdev(retenues), 2) if len(retenues) > 1 else 0.0,
        "min": round(min(retenues), 2),
        "max": round(max(retenues), 2),
        "n": len(retenues),
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Étude d'ablation sur trois configurations.")
    p.add_argument("--si", default=SI_DEFAUT, help=f"SI audité (défaut: {SI_DEFAUT})")
    p.add_argument("--repetitions", type=int, default=3,
                   help="répétitions par configuration (défaut: 3, minimum exigé)")
    p.add_argument("--configs", default="a,b,c,d",
                   help="configurations à exécuter (défaut: a,b,c,d)")
    p.add_argument("--dossier", default=DOSSIER_DEFAUT,
                   help=f"dossier des exécutions (défaut: {DOSSIER_DEFAUT})")
    p.add_argument("--traces", default=TRACES_DEFAUT,
                   help=f"dossier des journaux (défaut: {TRACES_DEFAUT})")
    p.add_argument("--sortie", default=SORTIE_DEFAUT,
                   help=f"résultat agrégé (défaut: {SORTIE_DEFAUT})")
    p.add_argument("--config-yaml", default=CONFIG_DEFAUT, help="fichier de configuration")
    p.add_argument("--refaire", action="store_true",
                   help="réexécuter même si le fichier de résultat existe déjà")
    args = p.parse_args()

    conf = charger_config(args.config_yaml)
    # Les trois modeles d'ablation sont lus dans leurs emplacements propres.
    # `modele_principal` designe le modele du PRODUIT ; le confondre avec la
    # configuration (c) faisait heriter `make audit` du modele le plus lent.
    ablation = conf["modeles_ablation"]
    petit = ablation["petit_8go"]
    autre = ablation["taille_differente"]
    tres_petit = ablation["tres_petit_ci"]

    configurations = {
        "a_sans_llm": {
            "libelle": "(a) référence sans modèle de langage",
            "modele": None, "digest": None,
        },
        "b_8go": {
            "libelle": f"(b) copilote avec {petit['etiquette']} (machine 8 Go)",
            "modele": petit["etiquette"], "digest": petit.get("digest"),
        },
        "c_16go": {
            "libelle": f"(c) copilote avec {autre['etiquette']} (second modèle, taille différente)",
            "modele": autre["etiquette"], "digest": autre.get("digest"),
        },
        "d_tres_petit": {
            "libelle": f"(d) copilote avec {tres_petit['etiquette']} (configuration supplémentaire)",
            "modele": tres_petit["etiquette"], "digest": tres_petit.get("digest"),
        },
    }
    demandees = {f"{c.strip()}_" for c in args.configs.split(",") if c.strip()}
    retenues = {k: v for k, v in configurations.items()
                if any(k.startswith(d) for d in demandees)}
    if not retenues:
        print(f"Aucune configuration reconnue dans « {args.configs} ».")
        return 2

    dossier, dossier_traces = Path(args.dossier), Path(args.traces)
    resultats: dict = {}
    debut_campagne = time.perf_counter()
    sortie_finale = Path(args.sortie)
    sortie_finale.parent.mkdir(parents=True, exist_ok=True)

    def ecrire_agrege(acquis: dict) -> None:
        """Ecrit l'agrege apres chaque configuration, et non seulement a la fin.

        Une campagne de plusieurs heures interrompue ne laissait qu'un agrege
        perime : seuls les fichiers par repetition survivaient. On ecrit au fur
        et a mesure pour qu'une interruption reste exploitable.
        """
        sortie_finale.write_text(json.dumps({
            "campagne_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "si": args.si,
            "repetitions": args.repetitions,
            "duree_campagne_s": round(time.perf_counter() - debut_campagne, 1),
            "criteres": CRITERES,
            "configurations": acquis,
        }, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    for cle, meta in retenues.items():
        print(f"\n===== {meta['libelle']} =====", flush=True)
        executions = []
        for rep in range(1, args.repetitions + 1):
            sortie = dossier / f"{cle}_rep{rep}.json"
            traces = dossier_traces / f"{cle}_rep{rep}.jsonl"
            etiquette = f"{cle} répétition {rep}/{args.repetitions}"

            if meta["modele"] is None:
                print(f"-- {etiquette} (déterministe)", flush=True)
                brut = executer_sans_llm(args.si)
            elif sortie.is_file() and not args.refaire:
                # Relecture seule : aucun sous-processus n'est lance. Un fichier
                # prive de duree mesuree ne peut pas etre repris sans fausser la
                # moyenne, on le reexecute alors franchement.
                brut = lire_resultat(sortie, None, None)
                if brut["duree_s"] is None:
                    print(f"-- {etiquette} : fichier sans durée mesurée, réexécution",
                          flush=True)
                    brut = executer_avec_llm(args.si, meta["modele"], sortie, traces)
                else:
                    print(f"-- {etiquette} : déjà fait, repris depuis {sortie}", flush=True)
                    brut["repris"] = True
            else:
                print(f"-- {etiquette} : exécution ({meta['modele']})…", flush=True)
                brut = executer_avec_llm(args.si, meta["modele"], sortie, traces)

            note = noter_plan(brut["plan"], brut["risque"])
            executions.append({
                "repetition": rep,
                "duree_s": brut["duree_s"],
                "trouvailles": brut["trouvailles"],
                "cbom_valide": brut["cbom_valide"],
                "verdict_realisable": brut["verdict_realisable"],
                "iterations": brut["iterations"],
                "echec": brut["echec"],
                "repris": brut.get("repris", False),
                "note_plan": note,
            })
            etat = "ÉCHEC" if brut["echec"] else "ok"
            print(f"   {etat} — {brut['duree_s']} s, {brut['trouvailles']} trouvaille(s), "
                  f"plan noté {note['score_pct']} %", flush=True)

        # Les agregats ne portent que sur les executions RETENUES : moyenner le
        # 0,0 % d'un plan de repli avec de vraies mesures fabrique une conclusion
        # fausse. Les echecs sont comptes a part, et leur nombre est publie.
        reussies = [e for e in executions if not e["echec"]]
        agr = {
            "duree_s": agreger([e["duree_s"] for e in reussies]),
            "trouvailles": agreger([e["trouvailles"] for e in reussies]),
            "score_plan_pct": agreger([e["note_plan"]["score_pct"] for e in reussies]),
            "score_forme_pct": agreger([e["note_plan"].get("score_forme_pct") for e in reussies]),
            "score_fond_pct": agreger([e["note_plan"].get("score_fond_pct") for e in reussies]),
            "vagues": agreger([e["note_plan"]["vagues"] for e in reussies]),
            "executions": len(executions),
            "retenues": len(reussies),
            "echecs": sum(1 for e in executions if e["echec"]),
            "criteres": {
                c: agreger([e["note_plan"]["criteres"].get(c) for e in reussies])
                for c in CRITERES
            },
        }
        resultats[cle] = {**meta, "executions": executions, "agrege": agr}
        ecrire_agrege(resultats)  # un arret apres cette configuration reste exploitable

    ecrire_agrege(resultats)

    # --- Compte rendu ---------------------------------------------------
    print("\n===== RÉSULTAT DE L'ABLATION =====")
    print("Moyennes calculées sur les exécutions retenues ; les échecs sont exclus.")
    print(f"{'configuration':<22}{'durée (s)':>14}{'plan (%)':>12}{'vagues':>9}"
          f"{'retenues':>10}{'échecs':>8}")
    for cle, r in resultats.items():
        a = r["agrege"]
        d = a["duree_s"]["moyenne"] if a["duree_s"] else 0
        s = a["score_plan_pct"]["moyenne"] if a["score_plan_pct"] else 0
        v = a["vagues"]["moyenne"] if a["vagues"] else 0
        print(f"{cle:<22}{d:>14.1f}{s:>12.1f}{v:>9.1f}"
              f"{a.get('retenues', 0):>10}{a['echecs']:>8}")
    print(f"\nAgrégé dans {sortie_finale}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
