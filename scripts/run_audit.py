"""Lance l'audit multi-agents via le graphe LangGraph.

  uv run python scripts/run_audit.py --structure   # affiche le graphe (rapide)
  uv run python scripts/run_audit.py --auto         # exécute, validation auto
  uv run python scripts/run_audit.py                # exécute, validation interactive

Robustesse (Lot 3g) : l'exécution est encadrée par un try/except (pas de
traceback brute, code de sortie non nul en cas d'échec) et l'état final complet
est persiste dans results/audit_resultat.json (plan avec champs 'standard' inclus).
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

from pqc_copilot.agents.base import charger_config, charger_outils, creer_llm
from pqc_copilot.etat import EtatAudit
from pqc_copilot.journal import Journal
from pqc_copilot.orchestrateur import construire_graphe

RESULTAT = Path("results/audit_resultat.json")


def _validation_cli(etat: EtatAudit) -> bool:
    print("\n=== PLAN PROPOSE ===")
    print(etat.plan.synthese if etat.plan else "(aucun plan)")
    if etat.plan:
        for v in etat.plan.vagues:
            print(f"  Vague {v.numero} [{v.priorite}] {v.intitule} : {v.action}")
    return input("\nValider le plan et lancer la demonstration ? [O/n] ").strip().lower() in ("", "o", "oui", "y")


def _ecrire_resultat(final: EtatAudit) -> None:
    """Persiste l'etat final complet (plan + champs 'standard' inclus) en JSON."""
    RESULTAT.parent.mkdir(parents=True, exist_ok=True)
    RESULTAT.write_text(
        json.dumps(final.model_dump(), ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    print(f"Resultat complet ecrit dans {RESULTAT}")


def _afficher_resume(final: EtatAudit) -> None:
    resume = final.analyse_risque.get("resume", {}) if final.analyse_risque else {}
    print("\n===== AUDIT TERMINE =====")
    print(f"Trouvailles : {len(final.findings)}")
    print(f"CBOM valide : {final.cbom_valide}")
    print(f"Priorites   : {resume.get('par_priorite')}")
    print(f"Plan        : {len(final.plan.vagues) if final.plan else 0} vagues, {final.iterations} iteration(s)")
    print(f"Verdict     : realisable={final.verdict.plan_realisable if final.verdict else None}")


async def principal(executer: bool, auto: bool) -> int:
    config = charger_config()
    llm = creer_llm(config)
    outils = await charger_outils()
    journal = Journal(chemin="traces/audit.jsonl")

    validation = (lambda e: True) if auto else _validation_cli
    graphe = construire_graphe(outils, llm, journal, demander_validation=validation)

    if not executer:
        gg = graphe.get_graph()
        print("Noeuds :", ", ".join(gg.nodes))
        print("Aretes :")
        for e in gg.edges:
            fleche = f"{e.source} -> {e.target}"
            print(f"  {fleche}" + ("  (conditionnelle)" if getattr(e, "conditional", False) else ""))
        return 0

    etat = EtatAudit(chemin_si="data/si_billing_A")
    try:
        final = await graphe.ainvoke(etat)
    except Exception as e:  # arret propre : pas de traceback brute pour l'utilisateur
        journal.message("Orchestrateur", "systeme", f"Echec de l'audit : {type(e).__name__}: {e}")
        print(f"\n!! AUDIT INTERROMPU : {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    final = EtatAudit(**final) if isinstance(final, dict) else final

    _afficher_resume(final)
    _ecrire_resultat(final)
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--structure", action="store_true", help="afficher le graphe sans l'executer")
    p.add_argument("--auto", action="store_true", help="auto-valider (non interactif)")
    args = p.parse_args()
    sys.exit(asyncio.run(principal(executer=not args.structure, auto=args.auto)))
