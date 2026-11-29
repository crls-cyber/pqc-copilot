"""Agent Cartographe : normalise l'inventaire en CBOM CycloneDX 1.6 et le valide.

Liste fermée : construire_cbom, valider_schema. Les findings étant volumineux,
le code appelle les outils avec l'état ; le modèle explique le résultat.
"""
from __future__ import annotations

from .base import decoder_dict, synthese

OUTILS = {"construire_cbom", "valider_schema"}

SYSTEME = (
    "Tu es le Cartographe d'un audit cryptographique. Tu normalises l'inventaire "
    "en CBOM CycloneDX 1.6 et tu confirmes sa validite au schema. Tu expliques le "
    "resultat en une phrase, sans inventer de chiffre."
)

NOM_SI = "SI billing (variante A)"


async def cartographier(etat, outils_tous: dict, llm, journal) -> tuple[dict, bool]:
    """Construit et valide le CBOM à partir des findings de l'état."""
    findings = [f.model_dump() for f in etat.findings]

    cbom = decoder_dict(await outils_tous["construire_cbom"].ainvoke(
        {"findings": findings, "nom_si": NOM_SI}))
    journal.appel_outil("Cartographe", "construire_cbom",
                        {"findings": f"{len(findings)} trouvailles", "nom_si": NOM_SI},
                        resultat={"composants": len(cbom.get("components", []))})

    val = decoder_dict(await outils_tous["valider_schema"].ainvoke({"cbom": cbom}))
    journal.appel_outil("Cartographe", "valider_schema", {"cbom": "<document>"}, resultat=val)
    valide = bool(val.get("valide"))

    await synthese(
        llm, SYSTEME,
        f"Le CBOM contient {len(cbom.get('components', []))} composants cryptographiques "
        f"et sa validation au schema CycloneDX 1.6 donne : {valide}. Resume en une phrase.",
        journal, "Cartographe",
    )
    return cbom, valide
