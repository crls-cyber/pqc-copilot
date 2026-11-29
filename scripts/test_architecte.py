"""Test cible de l'Architecte : analyse de risque synthetique -> plan source (RAG).

Fournit une analyse_risque minimale (2 actifs P0 signature + 1 actif P1 echange
de cle) et appelle architecturer(). But : verifier que le plan genere cite les
standards (source + page) recuperes par le RAG, pas de memoire.
"""
import asyncio

from pqc_copilot.agents.base import charger_config, charger_outils, creer_llm
from pqc_copilot.agents.architecte import architecturer
from pqc_copilot.etat import EtatAudit
from pqc_copilot.journal import Journal

ANALYSE = {
    "resume": {"P0": 2, "P1": 1, "casse_par_shor": 3, "total": 3},
    "actifs": [
        {"priorite": "P0", "primitive": "RSA-2048", "emplacement": "pki/server-tls.crt",
         "exposition_quantique": "signature", "statut_classique": "casse_par_shor"},
        {"priorite": "P0", "primitive": "ECDSA-P256", "emplacement": "ssh/ssh_host_ecdsa_key",
         "exposition_quantique": "signature", "statut_classique": "casse_par_shor"},
        {"priorite": "P1", "primitive": "ECDHE-P256", "emplacement": "nginx/tls.conf",
         "exposition_quantique": "echange_cle", "statut_classique": "casse_par_shor"},
    ],
}


async def main() -> None:
    config = charger_config()
    llm = creer_llm(config)
    outils = await charger_outils()
    journal = Journal("traces/test_architecte.jsonl")
    etat = EtatAudit(chemin_si="data/si_billing_A", analyse_risque=ANALYSE)

    plan = await architecturer(etat, outils, llm, journal)

    print("\n=== SYNTHESE ===")
    print(plan.synthese)
    print(f"\n=== {len(plan.vagues)} VAGUES ===")
    for v in plan.vagues:
        print(f"\nV{v.numero} - {v.intitule}  [{v.priorite}]")
        print(f"  actifs : {v.actifs}")
        print(f"  action : {v.action}")
        print(f"  justif : {v.justification}")
        print(f"  std    : {v.standard}")

    # Recapitulatif du sourcing effectivement journalise
    appels = [e for e in journal.lire()
              if e.get("type") == "appel_outil" and e.get("outil") == "rechercher_standard"]
    print(f"\n=== SOURCING : {len(appels)} appel(s) rechercher_standard ===")


if __name__ == "__main__":
    asyncio.run(main())
