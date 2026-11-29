"""Agent Démonstrateur : monte le TLS hybride, mesure, et vérifie le plan.

Liste fermée : bench_pqc (openssl ≥ 3.5 dans le conteneur). Le code lance la
mesure ; le modèle produit un VerdictDemo (sortie structurée) : le plan de
migration est-il réalisable au vu du coût mesuré ? C'est la boucle de
vérification du système (« démonstration en échec : plan à réviser »).

Robustesse (Lot 3g) : la mesure et la génération du verdict sont bornées par un
timeout ; si la mesure échoue on juge sans surcouts, et si la génération du
verdict échoue on produit un verdict de repli (non réalisable) qui conserve les
mesures et laisse la boucle de vérification se poursuivre dans sa limite.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from ..etat import VerdictDemo
from .base import TIMEOUT_LLM, TIMEOUT_OUTIL, borne, decoder_dict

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
    try:
        mesures = decoder_dict(await borne(
            outils_tous["bench_pqc"].ainvoke({"duree": duree}), TIMEOUT_OUTIL, "bench_pqc"))
        surcouts = mesures.get("surcouts", {}) if isinstance(mesures, dict) else {}
        journal.appel_outil("Démonstrateur", "bench_pqc", {"duree": duree}, resultat=surcouts)
    except Exception as e:  # robustesse : mesure en echec -> on juge sans surcouts
        journal.appel_outil("Démonstrateur", "bench_pqc", {"duree": duree}, erreur=str(e))
        surcouts = {}

    plan_resume = etat.plan.synthese if etat.plan else "(aucun plan fourni)"
    try:
        verdict = await borne(
            llm.with_structured_output(VerdictDemo).ainvoke([
                SystemMessage(content=SYSTEME),
                HumanMessage(content=(
                    f"Surcouts mesures du passage au post-quantique : {surcouts}.\n"
                    f"Plan de migration propose : {plan_resume}.\n"
                    f"Le plan est-il realisable au vu de ces couts ?"
                )),
            ]),
            TIMEOUT_LLM, "Demonstrateur.verdict")
    except Exception as e:  # repli : verdict indisponible -> non realisable (boucle bornee)
        journal.message("Démonstrateur", "systeme",
                        f"Verdict indisponible ({type(e).__name__}: {e}) ; repli.")
        verdict = VerdictDemo(
            plan_realisable=False,
            commentaire=f"Verdict LLM indisponible ({type(e).__name__}) ; mesures conservees.",
            mesures={})
    verdict.mesures = surcouts if isinstance(surcouts, dict) else {}
    journal.message("Démonstrateur", "assistant",
                    f"realisable={verdict.plan_realisable} — {verdict.commentaire}")
    return verdict
