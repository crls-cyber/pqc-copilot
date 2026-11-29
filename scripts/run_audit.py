"""Lance l'audit multi-agents via le graphe LangGraph.

  uv run python scripts/run_audit.py --structure   # affiche le graphe (rapide)
  uv run python scripts/run_audit.py --auto         # exécute, validation auto
  uv run python scripts/run_audit.py                # exécute, validation interactive
"""
import argparse
import asyncio

from pqc_copilot.agents.base import charger_config, charger_outils, creer_llm
from pqc_copilot.etat import EtatAudit
from pqc_copilot.journal import Journal
from pqc_copilot.orchestrateur import construire_graphe


def _validation_cli(etat: EtatAudit) -> bool:
    print("\n=== PLAN PROPOSE ===")
    print(etat.plan.synthese if etat.plan else "(aucun plan)")
    if etat.plan:
        for v in etat.plan.vagues:
            print(f"  Vague {v.numero} [{v.priorite}] {v.intitule} : {v.action}")
    return input("\nValider le plan et lancer la demonstration ? [O/n] ").strip().lower() in ("", "o", "oui", "y")


async def principal(executer: bool, auto: bool) -> None:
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
        return

    etat = EtatAudit(chemin_si="data/si_billing_A")
    final = await graphe.ainvoke(etat)
    final = EtatAudit(**final) if isinstance(final, dict) else final

    print("\n===== AUDIT TERMINE =====")
    print(f"Trouvailles : {len(final.findings)}")
    print(f"CBOM valide : {final.cbom_valide}")
    print(f"Priorites   : {final.analyse_risque.get('resume', {}).get('par_priorite') if final.analyse_risque else None}")
    print(f"Plan        : {len(final.plan.vagues) if final.plan else 0} vagues, {final.iterations} iteration(s)")
    print(f"Verdict     : realisable={final.verdict.plan_realisable if final.verdict else None}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--structure", action="store_true", help="afficher le graphe sans l'executer")
    p.add_argument("--auto", action="store_true", help="auto-valider (non interactif)")
    args = p.parse_args()
    asyncio.run(principal(executer=not args.structure, auto=args.auto))
