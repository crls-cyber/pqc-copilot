"""Lance l'audit multi-agents via le graphe LangGraph.

Interface en ligne de commande documentée (exigence §6.8 du sujet) : rejouer
une exécution unitaire, entièrement désignée par ses paramètres, et en
afficher les traces.

  # structure du graphe, sans exécution (rapide)
  uv run python scripts/run_audit.py --structure

  # exécution sur le SI par défaut, validation humaine interactive
  uv run python scripts/run_audit.py

  # exécution unitaire reproductible : SI, modèle, sortie et traces désignés
  uv run python scripts/run_audit.py --auto \
      --si data/si_payroll_B --modele qwen3:4b \
      --sortie results/raw/audit_B_4b_rep1.json \
      --traces traces/audit_B_4b_rep1.jsonl

  # relecture des traces d'une exécution déjà faite
  uv run python scripts/run_audit.py --afficher-traces traces/audit_B_4b_rep1.jsonl

Le fichier de résultat porte deux blocs : « execution », qui décrit les
paramètres exacts ayant produit la mesure (SI, modèle, graine, durée,
horodatage), et « resultat », l'état final complet du graphe. C'est ce qui
permet à une campagne d'ablation d'agréger des exécutions sans ambiguïté.

Robustesse (Lot 3g) : l'exécution est encadrée par un try/except (pas de
traceback brute, code de sortie non nul en cas d'échec) et l'état final est
persisté même si l'audit s'arrête proprement.
"""
import argparse
import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from pqc_copilot.agents.base import CONFIG_DEFAUT, charger_config, charger_outils, creer_llm
from pqc_copilot.etat import EtatAudit
from pqc_copilot.journal import Journal
from pqc_copilot.orchestrateur import construire_graphe

SI_DEFAUT = "data/si_billing_A"
SORTIE_DEFAUT = "results/audit_resultat.json"
TRACES_DEFAUT = "traces/audit.jsonl"


def _validation_cli(etat: EtatAudit) -> bool:
    print("\n=== PLAN PROPOSE ===")
    print(etat.plan.synthese if etat.plan else "(aucun plan)")
    if etat.plan:
        for v in etat.plan.vagues:
            print(f"  Vague {v.numero} [{v.priorite}] {v.intitule} : {v.action}")
    return input("\nValider le plan et lancer la demonstration ? [O/n] ").strip().lower() in ("", "o", "oui", "y")


def _ecrire_resultat(final: EtatAudit, chemin: Path, execution: dict) -> None:
    """Persiste les parametres d'execution et l'etat final complet en JSON."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(
        json.dumps({"execution": execution, "resultat": final.model_dump()},
                   ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    print(f"Resultat complet ecrit dans {chemin}")


def _afficher_resume(final: EtatAudit) -> None:
    resume = final.analyse_risque.get("resume", {}) if final.analyse_risque else {}
    print("\n===== AUDIT TERMINE =====")
    print(f"Trouvailles : {len(final.findings)}")
    print(f"CBOM valide : {final.cbom_valide}")
    print(f"Priorites   : {resume.get('par_priorite')}")
    print(f"Plan        : {len(final.plan.vagues) if final.plan else 0} vagues, {final.iterations} iteration(s)")
    print(f"Verdict     : realisable={final.verdict.plan_realisable if final.verdict else None}")


# --- Relecture des traces (seconde moitie de l'exigence 6.8) ---------------

def _abreger(valeur, largeur: int = 110) -> str:
    texte = valeur if isinstance(valeur, str) else json.dumps(valeur, ensure_ascii=False, default=str)
    texte = " ".join(texte.split())
    return texte if len(texte) <= largeur else texte[: largeur - 1] + "…"


def afficher_traces(chemin: Path, largeur: int, brut: bool) -> int:
    """Restitue le deroule d'un journal JSONL d'execution.

    Le format du journal n'est pas figé ici : l'affichage reconnait quelques
    clés usuelles (horodatage, agent, outil) et retombe sur un rendu générique
    pour tout le reste, de sorte qu'une évolution du journal ne casse pas la
    relecture.
    """
    if not chemin.is_file():
        print(f"Journal introuvable : {chemin}", file=sys.stderr)
        return 2

    lignes = chemin.read_text(encoding="utf-8").splitlines()
    n_messages = n_outils = n_erreurs = n_illisibles = 0

    print(f"=== Traces : {chemin} ({len(lignes)} ligne(s)) ===\n")
    for i, ligne in enumerate(lignes, 1):
        if not ligne.strip():
            continue
        if brut:
            print(ligne)
            continue
        try:
            e = json.loads(ligne)
        except json.JSONDecodeError:
            n_illisibles += 1
            print(f"{i:4}  (ligne illisible)")
            continue
        if not isinstance(e, dict):
            print(f"{i:4}  {_abreger(e, largeur)}")
            continue

        horo = next((str(e[k]) for k in ("horodatage", "timestamp", "ts", "date") if k in e), "")
        horo = horo[11:19] if len(horo) >= 19 else horo
        agent = next((str(e[k]) for k in ("agent", "nom_agent", "acteur") if k in e), "-")
        outil = next((str(e[k]) for k in ("outil", "nom_outil", "tool") if k in e), None)
        erreur = e.get("erreur")
        connues = {"horodatage", "timestamp", "ts", "date", "agent", "nom_agent",
                   "acteur", "outil", "nom_outil", "tool", "erreur"}
        reste = {k: v for k, v in e.items() if k not in connues}

        if erreur:
            n_erreurs += 1
            marque, corps = "ERREUR", f"{outil or ''} {erreur}".strip()
        elif outil:
            n_outils += 1
            marque, corps = "OUTIL ", f"{outil} {_abreger(reste, largeur)}"
        else:
            n_messages += 1
            marque, corps = "MSG   ", _abreger(reste, largeur)

        print(f"{i:4}  {horo:<9}{marque} {agent:<14} {corps}")

    if not brut:
        print(f"\n{n_messages} message(s), {n_outils} appel(s) d'outil, "
              f"{n_erreurs} erreur(s), {n_illisibles} ligne(s) illisible(s).")
    return 0


# --- Execution -------------------------------------------------------------

async def principal(args) -> int:
    config = charger_config(args.config)

    if args.modele:
        config["modele_principal"]["etiquette"] = args.modele
    if args.graine is not None:
        config["modele_principal"]["graine"] = args.graine

    llm = creer_llm(config)
    outils = await charger_outils()
    journal = Journal(chemin=str(args.traces))

    validation = (lambda e: True) if args.auto else _validation_cli
    graphe = construire_graphe(outils, llm, journal, demander_validation=validation)

    if args.structure:
        gg = graphe.get_graph()
        print("Noeuds :", ", ".join(gg.nodes))
        print("Aretes :")
        for e in gg.edges:
            fleche = f"{e.source} -> {e.target}"
            print(f"  {fleche}" + ("  (conditionnelle)" if getattr(e, "conditional", False) else ""))
        return 0

    m = config["modele_principal"]
    execution = {
        "si": str(args.si),
        "modele": m["etiquette"],
        "modele_digest": m.get("digest"),
        "temperature": m.get("temperature"),
        "graine": m.get("graine"),
        "num_ctx": m.get("num_ctx"),
        "config": str(args.config),
        "traces": str(args.traces),
        "validation": "auto" if args.auto else "interactive",
        "debut": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    print(f"Audit : SI={execution['si']} modele={execution['modele']} "
          f"graine={execution['graine']} traces={execution['traces']}")

    depart = time.perf_counter()
    etat = EtatAudit(chemin_si=str(args.si))
    try:
        final = await graphe.ainvoke(etat)
    except Exception as e:  # arret propre : pas de traceback brute pour l'utilisateur
        journal.message("Orchestrateur", "systeme", f"Echec de l'audit : {type(e).__name__}: {e}")
        execution["duree_s"] = round(time.perf_counter() - depart, 1)
        execution["echec"] = f"{type(e).__name__}: {e}"
        print(f"\n!! AUDIT INTERROMPU apres {execution['duree_s']} s : "
              f"{type(e).__name__}: {e}", file=sys.stderr)
        return 1
    final = EtatAudit(**final) if isinstance(final, dict) else final

    execution["duree_s"] = round(time.perf_counter() - depart, 1)
    _afficher_resume(final)
    print(f"Duree       : {execution['duree_s']} s")
    _ecrire_resultat(final, Path(args.sortie), execution)
    return 0


def analyser_arguments(argv=None):
    p = argparse.ArgumentParser(
        description="Audit multi-agents : execution unitaire rejouable et relecture des traces.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--structure", action="store_true",
                   help="afficher le graphe sans l'executer")
    p.add_argument("--auto", action="store_true",
                   help="auto-valider le plan (non interactif, pour les campagnes)")
    p.add_argument("--si", default=SI_DEFAUT,
                   help=f"racine du SI a auditer (defaut: {SI_DEFAUT})")
    p.add_argument("--modele", default=None,
                   help="etiquette Ollama surchargeant config/experiment.yaml (ex: qwen3:4b)")
    p.add_argument("--graine", type=int, default=None,
                   help="graine surchargeant celle de la configuration")
    p.add_argument("--config", default=CONFIG_DEFAUT,
                   help=f"fichier de configuration (defaut: {CONFIG_DEFAUT})")
    p.add_argument("--sortie", default=SORTIE_DEFAUT,
                   help=f"fichier de resultat JSON (defaut: {SORTIE_DEFAUT})")
    p.add_argument("--traces", default=TRACES_DEFAUT,
                   help=f"journal JSONL de l'execution (defaut: {TRACES_DEFAUT})")
    p.add_argument("--afficher-traces", metavar="JOURNAL", default=None,
                   help="relire un journal JSONL et afficher son deroule, puis quitter")
    p.add_argument("--largeur", type=int, default=110,
                   help="largeur d'abregement a l'affichage des traces (defaut: 110)")
    p.add_argument("--brut", action="store_true",
                   help="avec --afficher-traces : afficher les lignes JSON telles quelles")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = analyser_arguments()
    if args.afficher_traces:
        sys.exit(afficher_traces(Path(args.afficher_traces), args.largeur, args.brut))
    sys.exit(asyncio.run(principal(args)))
