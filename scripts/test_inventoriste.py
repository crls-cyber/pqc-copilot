"""Exécute l'agent Inventoriste sur le SI fictif et affiche résultat + journal.

Usage (depuis la racine) : uv run python scripts/test_inventoriste.py
"""
import asyncio
import collections

from pqc_copilot.agents.base import charger_config, charger_outils, creer_llm
from pqc_copilot.agents.inventoriste import inventorier
from pqc_copilot.etat import EtatAudit
from pqc_copilot.journal import Journal


async def principal() -> None:
    config = charger_config()
    llm = creer_llm(config)
    outils = await charger_outils()

    etat = EtatAudit(chemin_si="data/si_billing_A")
    journal = Journal(chemin="traces/test_inventoriste.jsonl")

    findings = await inventorier(etat, outils, llm, journal)
    etat.findings = findings

    par_type = collections.Counter(f.type for f in findings)
    print(f"\n=== Inventoriste : {len(findings)} trouvailles (reference deterministe : 54) ===")
    print("Par type :", dict(par_type))

    print("\n=== Appels d'outils journalises ===")
    for e in journal.lire():
        if e["type"] != "appel_outil":
            continue
        if "erreur" in e:
            print(f"  {e['outil']}({e['arguments']}) -> ERREUR: {e['erreur']}")
        else:
            r = e.get("resultat")
            n = len(r) if isinstance(r, list) else "ok"
            print(f"  {e['outil']}({e['arguments']}) -> {n}")


if __name__ == "__main__":
    asyncio.run(principal())
