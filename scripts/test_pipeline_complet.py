"""Pipeline complet : les cinq agents enchaînés sur le SI fictif.

Inventoriste -> Cartographe -> Analyste -> Architecte -> Démonstrateur.
Usage (racine) : uv run python scripts/test_pipeline_complet.py
"""
import asyncio

from pqc_copilot.agents.analyste import analyser
from pqc_copilot.agents.architecte import architecturer
from pqc_copilot.agents.base import charger_config, charger_outils, creer_llm
from pqc_copilot.agents.cartographe import cartographier
from pqc_copilot.agents.demonstrateur import demontrer
from pqc_copilot.agents.inventoriste import inventorier
from pqc_copilot.etat import EtatAudit
from pqc_copilot.journal import Journal


async def principal() -> None:
    config = charger_config()
    llm = creer_llm(config)
    outils = await charger_outils()

    etat = EtatAudit(chemin_si="data/si_billing_A")
    journal = Journal(chemin="traces/pipeline_complet.jsonl")

    print("[1/5 Inventoriste]")
    etat.findings = await inventorier(etat, outils, llm, journal)
    print(f"  -> {len(etat.findings)} trouvailles")

    print("[2/5 Cartographe]")
    etat.cbom, etat.cbom_valide = await cartographier(etat, outils, llm, journal)
    print(f"  -> CBOM {len(etat.cbom.get('components', []))} composants, valide={etat.cbom_valide}")

    print("[3/5 Analyste]")
    etat.analyse_risque = await analyser(etat, outils, llm, journal)
    print(f"  -> {etat.analyse_risque.get('resume', {}).get('par_priorite')}")

    print("[4/5 Architecte]")
    etat.plan = await architecturer(etat, outils, llm, journal)
    print(f"  -> plan : {len(etat.plan.vagues)} vagues")

    print("[5/5 Demonstrateur]")
    etat.verdict = await demontrer(etat, outils, llm, journal)
    print(f"  -> plan_realisable = {etat.verdict.plan_realisable}")

    print("\n=== PLAN DE MIGRATION ===")
    print(etat.plan.synthese)
    for v in etat.plan.vagues:
        actifs = f" ({len(v.actifs)} actifs)" if v.actifs else ""
        print(f"  Vague {v.numero} [{v.priorite}] {v.intitule}{actifs} : {v.action}")

    print("\n=== VERDICT DU DEMONSTRATEUR ===")
    print(etat.verdict.commentaire)


if __name__ == "__main__":
    asyncio.run(principal())
