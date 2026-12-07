"""Garde-fou contre l'approbation d'un plan vide (regression du 2026-12-06).

Contexte mesure : lors de la premiere repetition de la configuration (b) de la
campagne d'ablation, la generation du plan par l'Architecte a depasse sa borne de
temps. L'agent s'est replie sur un PlanMigration a zero vague -- comportement
voulu, le pipeline ne doit pas s'interrompre. Mais la validation automatique a
repondu « plan approuve=True », le routeur a envoye le Demonstrateur mesurer un
artefact inexistant pendant vingt minutes, et l'execution a ete enregistree comme
reussie avec une note de plan de 0,0 %.

Ces tests verrouillent les trois invariants qui en decoulent :
  1. un plan sans vague n'est pas exploitable ;
  2. la validation automatique le refuse ;
  3. le routeur arrete l'audit meme si la validation a ete accordee -- le
     garde-fou ne depend donc pas du callback fourni par l'appelant.
"""
from __future__ import annotations

import pytest

from pqc_copilot.etat import EtatAudit, PlanMigration, Vague
from pqc_copilot.orchestrateur import (
    _router_validation,
    _validation_automatique,
    plan_exploitable,
)


def _etat(**kw) -> EtatAudit:
    """EtatAudit minimal : `chemin_si` est un champ obligatoire du modele."""
    return EtatAudit(chemin_si="data/si_billing_A", **kw)


def _vague(numero: int) -> Vague:
    """Vague renseignee, conforme aux champs utilises par plan_heuristique()."""
    return Vague(
        numero=numero,
        intitule=f"Vague {numero}",
        priorite="P0",
        actifs=[f"fichier_{numero}.conf"],
        action="Remplacer la primitive.",
        justification="Test.",
        standard=None,
        effort_jours=1,
        dependances=[] if numero == 1 else [f"Vague {numero - 1}"],
    )


def _plan_de_repli() -> PlanMigration:
    """Exactement ce que produit l'Architecte quand sa generation echoue."""
    # model_construct : un plan sans vague ne valide plus le schema, et c'est
    # precisement ce que le garde-fou doit savoir reconnaitre.
    return PlanMigration.model_construct(
        synthese="Plan indisponible (echec generation : TimeoutError).",
        vagues=[],
    )


def _plan_complet() -> PlanMigration:
    return PlanMigration(synthese="Trois vagues.", vagues=[_vague(n) for n in (1, 2, 3)])


# --- 1. Exploitabilite -----------------------------------------------------

@pytest.mark.parametrize("plan, attendu", [
    (None, False),
    (_plan_de_repli(), False),
    (_plan_complet(), True),
])
def test_plan_exploitable(plan, attendu):
    assert plan_exploitable(_etat(plan=plan)) is attendu


# --- 2. Validation automatique --------------------------------------------

def test_validation_automatique_refuse_un_plan_vide():
    """Le defaut historique renvoyait True sans condition : il ne doit plus."""
    assert _validation_automatique(_etat(plan=_plan_de_repli())) is False


def test_validation_automatique_refuse_un_plan_absent():
    assert _validation_automatique(_etat(plan=None)) is False


def test_validation_automatique_accepte_un_plan_complet():
    assert _validation_automatique(_etat(plan=_plan_complet())) is True


# --- 3. Routage ------------------------------------------------------------

def test_routeur_arrete_un_plan_vide_meme_si_la_validation_est_accordee():
    """Invariant central : le garde-fou ne depend pas du callback de l'appelant.

    Un appelant qui passe son propre `lambda etat: True` ne peut plus faire
    mesurer un plan inexistant.
    """
    assert _router_validation(
        _etat(plan=_plan_de_repli(), validation_humaine=True)) == "fin"


def test_routeur_arrete_un_plan_absent_meme_si_la_validation_est_accordee():
    assert _router_validation(_etat(plan=None, validation_humaine=True)) == "fin"


def test_routeur_poursuit_sur_un_plan_complet_approuve():
    assert _router_validation(
        _etat(plan=_plan_complet(), validation_humaine=True)) == "demonstrateur"


def test_routeur_arrete_un_plan_complet_refuse():
    """Le refus explicite de l'operateur reste souverain."""
    assert _router_validation(
        _etat(plan=_plan_complet(), validation_humaine=False)) == "fin"
