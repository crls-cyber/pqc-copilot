"""État partagé typé du système multi-agents et sorties structurées.

`EtatAudit` est le schéma d'état porté par le graphe LangGraph : chaque agent
le lit et le complète (findings → CBOM → risque → plan → mesures). Les sorties
que le modèle de langage *génère* (et non les données déterministes des outils)
sont des modèles Pydantic validés : `PlanMigration` pour l'Architecte,
`VerdictDemo` pour le Démonstrateur.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from .modeles import CryptoFinding


class Vague(BaseModel):
    """Une vague de la feuille de route de migration."""
    numero: int = Field(description="ordre de la vague (1 = la plus urgente)")
    intitule: str = Field(description="titre court de la vague")
    priorite: str = Field(description="priorité dominante : P0, P1, P2 ou P3")
    actifs: list[str] = Field(default_factory=list, description="emplacements des actifs concernés")
    action: str = Field(description="action de migration recommandée")
    justification: str = Field(description="pourquoi cette vague, à ce rang")
    effort_jours: int = Field(default=0, description="effort estimé en jours-homme (0 = non estimé)")
    dependances: list[str] = Field(
        default_factory=list,
        description="prérequis ou vagues dont celle-ci dépend (vide pour la première)")
    standard: str | None = Field(default=None, description="référence normative (FIPS/ANSSI/NIST)")


class PlanMigration(BaseModel):
    """Sortie structurée de l'Architecte : plan de migration priorisé."""
    synthese: str = Field(description="synthèse en quelques phrases")
    vagues: list[Vague] = Field(default_factory=list)


class VerdictDemo(BaseModel):
    """Sortie du Démonstrateur : la démonstration valide-t-elle le plan ?"""
    plan_realisable: bool = Field(description="le plan est-il démontrable en pratique ?")
    commentaire: str = Field(description="ce que la démonstration établit ou contredit")
    mesures: dict = Field(default_factory=dict, description="métriques du bench (tailles, handshake)")


class EtatAudit(BaseModel):
    """État partagé typé, complété successivement par les cinq agents."""
    chemin_si: str = Field(description="racine du SI à auditer")

    # Inventoriste
    findings: list[CryptoFinding] = Field(default_factory=list)
    # Cartographe
    cbom: dict | None = None
    cbom_valide: bool | None = None
    # Analyste risque
    analyse_risque: dict | None = None
    # Architecte
    plan: PlanMigration | None = None
    # Démonstrateur
    verdict: VerdictDemo | None = None

    # Orchestration
    validation_humaine: bool = Field(default=False, description="l'humain a approuvé la suite")
    iterations: int = Field(default=0, description="nombre de révisions du plan (boucle de vérification)")
