"""Agent Démonstrateur : monte le TLS hybride, mesure, et vérifie le plan.

Liste fermée : bench_pqc (openssl ≥ 3.5 dans le conteneur). Le code lance la
mesure ; le modèle produit un VerdictDemo (sortie structurée) : le plan de
migration est-il réalisable au vu du coût mesuré ? C'est la boucle de
vérification du système (« démonstration en échec : plan à réviser »).
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from ..etat import VerdictDemo
from .base import decoder_dict

OUTILS = {"bench_pqc"}

SYSTEME = (
    "Tu es le Demonstrateur d'une migration post-quantique. Tu disposes des "
    "mesures reelles du demonstrateur TLS 1.3 hybride (X25519MLKEM768 + ML-DSA-65). "
    "Tu juges si le plan de migration propose est REALISABLE en pratique au vu des "
    "surcouts mesures (taille et debit de handshake). Le post-quantique coute "
    "surtout en taille ; un surcout de taille important mais un debit preserve "
    "reste realisable. Reponds par un verdict et une justification courte."
)


async def demontrer(etat, outils_tous: dict, llm, journal, duree: int = 2) -> VerdictDemo:
    """Mesure le démonstrateur et rend un verdict sur la réalisabilité du plan."""
    mesures = decoder_dict(await outils_tous["bench_pqc"].ainvoke({"duree": duree}))
    surcouts = mesures.get("surcouts", {})
    journal.appel_outil("Démonstrateur", "bench_pqc", {"duree": duree}, resultat=surcouts)

    plan_resume = etat.plan.synthese if etat.plan else "(aucun plan fourni)"
    verdict = await llm.with_structured_output(VerdictDemo).ainvoke([
        SystemMessage(content=SYSTEME),
        HumanMessage(content=(
            f"Surcouts mesures du passage au post-quantique : {surcouts}.\n"
            f"Plan de migration propose : {plan_resume}.\n"
            f"Le plan est-il realisable au vu de ces couts ?"
        )),
    ])
    verdict.mesures = surcouts if isinstance(surcouts, dict) else {}
    journal.message("Démonstrateur", "assistant",
                    f"realisable={verdict.plan_realisable} — {verdict.commentaire}")
    return verdict
