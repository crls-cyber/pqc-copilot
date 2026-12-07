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
    # `actifs` et `effort_jours` sont REQUIS : sans valeur par defaut, ils
    # entrent dans la liste "required" du schema JSON qui contraint la
    # generation. Mesure du 2026-12-06 : tant qu'ils etaient facultatifs, la
    # sortie structuree les omettait systematiquement -- alors que le meme
    # modele, en generation libre et avec le meme prompt, enumerait les actifs
    # avec leur chemin exact. Ce que la grille d'ablation note, le schema doit
    # l'exiger ; et le diagramme de Gantt publie ne peut se passer d'une duree.
    actifs: list[str] = Field(
        description="emplacements des actifs concernés, repris mot pour mot du "
                    "contexte (ex. « data/si/api/core/crypto.py:36 ») ; "
                    "au moins un par vague")
    action: str = Field(description="action de migration recommandée")
    justification: str = Field(description="pourquoi cette vague, à ce rang")
    effort_jours: int = Field(
        description="effort estimé en jours-homme, entier strictement positif")
    # Requis : la grille d'ablation note `dependances_explicites`, le schema
    # doit donc l'exiger. Une liste vide reste legitime pour la premiere vague.
    dependances: list[str] = Field(
        description="vagues préalables, désignées par leur numéro "
                    "(ex. [\"Vague 1\"]) ; liste vide pour la première vague")
    standard: str | None = Field(default=None, description="référence normative (FIPS/ANSSI/NIST)")


class PlanMigration(BaseModel):
    """Sortie structurée de l'Architecte : plan de migration priorisé."""
    # Borne explicite : la sortie structuree recopiait le resume de risque entier
    # dans ce champ avant d'aborder la premiere vague (mesure du 2026-12-06).
    synthese: str = Field(
        description="synthèse du plan en deux phrases au plus ; ne jamais y "
                    "recopier le contexte ni les chiffres du résumé de risque")
    # Requis, et non vide. Mesure du 2026-12-07 : `actifs` et `effort_jours`
    # etant devenus obligatoires dans Vague, produire une vague est devenu
    # couteux, tandis que n'en produire AUCUNE restait legal -- cette liste
    # portait une valeur par defaut. qwen3:4b a pris cette sortie trois fois sur
    # trois, emettant une synthese et zero vague, sans la moindre erreur.
    #
    # Le nombre n'est deliberement PAS fige a trois : le critere `trois_vagues`
    # de la grille deviendrait vrai par construction, et l'ablation perdrait l'un
    # de ses sept criteres. Le prompt demande trois vagues ; le schema exige
    # seulement qu'il y en ait.
    vagues: list[Vague] = Field(
        min_length=1,
        description="les vagues du plan, dans l'ordre ; le prompt en demande trois")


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
