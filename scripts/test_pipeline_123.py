"""Pipeline partiel : Inventoriste -> Cartographe -> Analyste.

Teste le flux de données entre agents (findings -> CBOM -> scores Mosca).
Usage (racine) : uv run python scripts/test_pipeline_123.py
"""
import asyncio

from pqc_copilot.agents.analyste import analyser
from pqc_copilot.agents.base import charger_config, charger_outils, creer_llm
from pqc_copilot.agents.cartographe import cartographier
from pqc_copilot.agents.inventoriste import inventorier
from pqc_copilot.etat import EtatAudit
from pqc_copilot.journal import Journal


async def principal() -> None:
    config = charger_config()
    llm = creer_llm(config)
    outils = await charger_outils()

    etat = EtatAudit(chemin_si="data/si_billing_A")
    journal = Journal(chemin="traces/pipeline_123.jsonl")

    print("[Inventoriste] ...")
    etat.findings = await inventorier(etat, outils, llm, journal)
    print(f"  -> {len(etat.findings)} trouvailles")

    print("[Cartographe] ...")
    etat.cbom, etat.cbom_valide = await cartographier(etat, outils, llm, journal)
    print(f"  -> CBOM {len(etat.cbom.get('components', []))} composants, valide={etat.cbom_valide}")

    print("[Analyste] ...")
    etat.analyse_risque = await analyser(etat, outils, llm, journal)
    print(f"  -> priorites {etat.analyse_risque.get('resume', {}).get('par_priorite')}")

    print("\n=== Syntheses des agents ===")
    for e in journal.lire():
        if (e["type"] == "message" and e.get("role") == "assistant"
                and e.get("contenu") and e["contenu"] != "(appel d'outil)"):
            print(f"  [{e['agent']}] {e['contenu'][:200]}")


if __name__ == "__main__":
    asyncio.run(principal())
