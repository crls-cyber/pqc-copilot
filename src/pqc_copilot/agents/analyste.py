"""Agent Analyste risque : évalue le risque quantique (Mosca) de chaque actif.

Liste fermée : score_mosca. Le code applique l'outil déterministe aux findings
de l'état ; le modèle explique les priorités obtenues.
"""
from __future__ import annotations

from .base import decoder_dict, synthese

OUTILS = {"score_mosca"}

SYSTEME = (
    "Tu es l'Analyste risque d'un audit cryptographique post-quantique. Tu evalues "
    "l'exposition au quantique (Shor/Grover), tu appliques l'inegalite de Mosca et "
    "tu expliques la priorisation (P0 immediat a P3 surveiller), sans inventer de "
    "chiffre : seuls les scores de l'outil font foi."
)


async def analyser(etat, outils_tous: dict, llm, journal) -> dict:
    """Calcule l'analyse de risque Mosca à partir des findings de l'état."""
    findings = [f.model_dump() for f in etat.findings]

    analyse = decoder_dict(await outils_tous["score_mosca"].ainvoke({"findings": findings}))
    resume = analyse.get("resume", {})
    journal.appel_outil("Analyste", "score_mosca",
                        {"findings": f"{len(findings)} trouvailles"}, resultat=resume)

    await synthese(
        llm, SYSTEME,
        f"Resultats de l'analyse de risque : {resume}. Resume la priorisation en une phrase.",
        journal, "Analyste",
    )
    return analyse
