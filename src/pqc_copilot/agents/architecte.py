"""Agent Architecte : rédige le plan de migration priorisé (sortie structurée).

Liste fermée : rechercher_standard (RAG FIPS/ANSSI/NIST — branché au Lot 3f ;
cette première version raisonne sur l'analyse de risque sans sourcing indexé).
Le modèle GÉNÈRE un PlanMigration validé par Pydantic à partir d'un résumé des
actifs prioritaires (il ne manipule pas les findings bruts).
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from ..etat import PlanMigration

OUTILS = {"rechercher_standard"}  # utilisé à partir du Lot 3f (RAG)

SYSTEME = (
    "Tu es l'Architecte d'une migration post-quantique. A partir de l'analyse de "
    "risque, tu rediges un plan de migration en VAGUES priorisees (la vague 1 = la "
    "plus urgente). Pour chaque vague : un intitule, la priorite dominante (P0 a "
    "P3), les emplacements d'actifs concernes, l'action de migration et sa "
    "justification. Reste concis (phrases courtes). Cible : ML-KEM-768 pour "
    "l'echange, ML-DSA-65 pour les signatures, AES-256 et SHA-384 pour le "
    "symetrique. Tu ne cites un standard que si tu en es sur (FIPS 203/204/205)."
)


def _contexte(etat) -> str:
    analyse = etat.analyse_risque or {}
    resume = analyse.get("resume", {})
    actifs = analyse.get("actifs", [])
    prioritaires = [
        f"{a.get('priorite')} | {a.get('primitive')} | {a.get('emplacement')} "
        f"| {a.get('exposition_quantique')} | {a.get('statut_classique')}"
        for a in actifs if a.get("priorite") in ("P0", "P1")
    ]
    return (
        f"Synthese du risque : {resume}.\n"
        f"Actifs prioritaires (priorite | primitive | emplacement | exposition | statut) :\n"
        + "\n".join(prioritaires[:40])
    )


async def architecturer(etat, outils_tous: dict, llm, journal) -> PlanMigration:
    """Génère le plan de migration priorisé à partir de l'analyse de risque."""
    plan = await llm.with_structured_output(PlanMigration).ainvoke([
        SystemMessage(content=SYSTEME),
        HumanMessage(content=_contexte(etat)),
    ])
    journal.message("Architecte", "assistant",
                    f"{plan.synthese} ({len(plan.vagues)} vagues)")
    return plan
