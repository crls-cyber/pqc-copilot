"""Orchestrateur LangGraph : assemble les cinq agents en un graphe d'audit.

Flux : Inventoriste → Cartographe → Analyste → Architecte → [validation humaine]
→ Démonstrateur → (verdict négatif : retour Architecte, sinon fin).

- État partagé typé : EtatAudit (Pydantic).
- Validation humaine : un callback (interactif en CLI, auto en make reproduce),
  appelé avant que le Démonstrateur agisse ; si refusée, l'audit s'arrête.
- Boucle de vérification : plafonnée par max_iterations.

Les routeurs renvoient des libellés ("demonstrateur", "architecte", "fin"), ce
qui les rend testables sans LangGraph ni modèle.
"""
from __future__ import annotations

from .etat import EtatAudit


def _router_validation(etat: EtatAudit) -> str:
    """Après validation humaine : poursuivre vers le Démonstrateur, ou arrêter."""
    return "demonstrateur" if etat.validation_humaine else "fin"


def _router_verification(etat: EtatAudit, max_iterations: int = 2) -> str:
    """Boucle de vérification : réviser le plan si non réalisable (dans la limite)."""
    if etat.verdict and not etat.verdict.plan_realisable and etat.iterations <= max_iterations:
        return "architecte"
    return "fin"


def construire_graphe(outils: dict, llm, journal, demander_validation=None,
                      max_iterations: int = 2):
    """Construit et compile le graphe de l'audit multi-agents."""
    from langgraph.graph import END, START, StateGraph

    from .agents.analyste import analyser
    from .agents.architecte import architecturer
    from .agents.cartographe import cartographier
    from .agents.demonstrateur import demontrer
    from .agents.inventoriste import inventorier

    if demander_validation is None:
        demander_validation = lambda etat: True  # auto en l'absence de callback

    async def n_inventoriste(etat: EtatAudit) -> dict:
        return {"findings": await inventorier(etat, outils, llm, journal)}

    async def n_cartographe(etat: EtatAudit) -> dict:
        cbom, valide = await cartographier(etat, outils, llm, journal)
        return {"cbom": cbom, "cbom_valide": valide}

    async def n_analyste(etat: EtatAudit) -> dict:
        return {"analyse_risque": await analyser(etat, outils, llm, journal)}

    async def n_architecte(etat: EtatAudit) -> dict:
        plan = await architecturer(etat, outils, llm, journal)
        return {"plan": plan, "iterations": etat.iterations + 1}

    async def n_validation(etat: EtatAudit) -> dict:
        ok = bool(demander_validation(etat))
        journal.message("Humain", "validation", f"plan approuve={ok}")
        return {"validation_humaine": ok}

    async def n_demonstrateur(etat: EtatAudit) -> dict:
        return {"verdict": await demontrer(etat, outils, llm, journal)}

    g = StateGraph(EtatAudit)
    g.add_node("inventoriste", n_inventoriste)
    g.add_node("cartographe", n_cartographe)
    g.add_node("analyste", n_analyste)
    g.add_node("architecte", n_architecte)
    g.add_node("validation", n_validation)
    g.add_node("demonstrateur", n_demonstrateur)

    g.add_edge(START, "inventoriste")
    g.add_edge("inventoriste", "cartographe")
    g.add_edge("cartographe", "analyste")
    g.add_edge("analyste", "architecte")
    g.add_edge("architecte", "validation")
    g.add_conditional_edges("validation", _router_validation,
                            {"demonstrateur": "demonstrateur", "fin": END})
    g.add_conditional_edges("demonstrateur",
                            lambda e: _router_verification(e, max_iterations),
                            {"architecte": "architecte", "fin": END})
    return g.compile()
