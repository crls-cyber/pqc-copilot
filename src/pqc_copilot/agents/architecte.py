"""Agent Architecte : rédige le plan de migration priorisé (sortie structurée).

Liste fermée : rechercher_standard (RAG FIPS/ANSSI/NIST). Le code interroge le
RAG sur les thèmes de migration et injecte les passages trouvés dans le contexte ;
le modèle GÉNÈRE ensuite un PlanMigration validé par Pydantic à partir du résumé
des actifs prioritaires et de ces références (il ne manipule pas les findings bruts).

Robustesse (Lot 3g) : le sourcing et la génération du plan sont bornés par un
timeout ; si la génération structurée échoue (timeout, JSON invalide, réponse
vide), un plan de repli minimal mais valide est produit pour ne pas bloquer le
pipeline.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from ..etat import PlanMigration
from .base import TIMEOUT_LLM, TIMEOUT_OUTIL, borne, decoder

OUTILS = {"rechercher_standard"}  # RAG FIPS/ANSSI/NIST

REQUETES_SOURCING = (
    "hybridation migration vers la cryptographie post-quantique",
    "ML-KEM mecanisme d'encapsulation de cle post-quantique",
    "ML-DSA signature numerique post-quantique",
)

SYSTEME = (
    "Tu es l'Architecte d'une migration post-quantique. A partir de l'analyse de "
    "risque, tu rediges un plan de migration en VAGUES priorisees (la vague 1 = la "
    "plus urgente). Pour chaque vague : un intitule, la priorite dominante (P0 a "
    "P3), les emplacements d'actifs concernes, l'action de migration et sa "
    "justification. Reste concis (phrases courtes). Cible : ML-KEM-768 pour "
    "l'echange, ML-DSA-65 pour les signatures, AES-256 et SHA-384 pour le "
    "symetrique. Appuie tes justifications sur les References de standards fournies "
    "(cite-les par source et page) ; ne cite aucun standard de memoire. Renseigne "
    "le champ 'standard' de CHAQUE vague avec la reference normative principale "
    "issue des References fournies, au format 'source p.N' (ex. "
    "'FIPS-204-ML-DSA.pdf p.17') ; laisse-le vide seulement si aucune reference "
    "ne s'applique."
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


async def _sourcer(outils_tous: dict, journal, k: int = 2) -> str:
    """Interroge le RAG (via MCP) sur les thèmes de migration ; renvoie un bloc de références."""
    outil = outils_tous.get("rechercher_standard")
    if outil is None:
        return ""
    vus: set = set()
    lignes: list[str] = []
    for q in REQUETES_SOURCING:
        try:
            passages = decoder(await borne(
                outil.ainvoke({"requete": q, "k": k}), TIMEOUT_OUTIL, "rechercher_standard"))
        except Exception as e:  # robustesse : le sourcing ne doit pas bloquer le plan
            journal.appel_outil("Architecte", "rechercher_standard",
                                {"requete": q}, erreur=str(e))
            continue
        journal.appel_outil("Architecte", "rechercher_standard",
                            {"requete": q}, resultat=passages)
        for p in passages:
            if not isinstance(p, dict):
                continue
            cle = (p.get("source"), p.get("page"))
            if cle in vus:
                continue
            vus.add(cle)
            extrait = " ".join(str(p.get("extrait", "")).split())[:300]
            lignes.append(f"[{p.get('source')} p.{p.get('page')}] {extrait}")
    return "\n".join(lignes)


async def architecturer(etat, outils_tous: dict, llm, journal) -> PlanMigration:
    """Génère le plan de migration priorisé, sourcé sur les standards (RAG)."""
    references = await _sourcer(outils_tous, journal)
    contexte = _contexte(etat)
    if references:
        contexte += "\n\nReferences de standards (source, page, extrait) :\n" + references
    try:
        plan = await borne(
            llm.with_structured_output(PlanMigration).ainvoke([
                SystemMessage(content=SYSTEME),
                HumanMessage(content=contexte),
            ]),
            TIMEOUT_LLM, "Architecte.plan")
    except Exception as e:  # repli : plan minimal valide, le pipeline continue
        journal.message("Architecte", "systeme",
                        f"Generation du plan echouee ({type(e).__name__}: {e}) ; plan de repli.")
        plan = PlanMigration(
            synthese=f"Plan indisponible (echec generation : {type(e).__name__}).",
            vagues=[])
    journal.message("Architecte", "assistant",
                    f"{plan.synthese} ({len(plan.vagues)} vagues)")
    return plan
