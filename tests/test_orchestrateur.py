"""Tests des routeurs de l'orchestrateur (logique de flux, sans LLM ni LangGraph)."""
from pqc_copilot.etat import EtatAudit, PlanMigration, Vague, VerdictDemo
from pqc_copilot.orchestrateur import _router_validation, _router_verification


def _etat(**kw):
    return EtatAudit(chemin_si="data/si_billing_A", **kw)


def _plan():
    """Plan minimal mais renseigne : au moins une vague.

    Depuis le 2026-12-06, `_router_validation` arrete l'audit quand le plan n'a
    aucune vague -- un plan vide est le repli que l'Architecte produit apres un
    echec de generation, et le faire mesurer n'a aucun sens. Les deux tests de
    validation doivent donc porter un vrai plan : sans lui, le premier echoue et
    le second passe pour la mauvaise raison.
    """
    return PlanMigration(synthese="Plan de test.", vagues=[Vague(
        numero=1, intitule="Retrait des primitives cassees", priorite="P0",
        actifs=["api/tls.conf"], action="Remplacer la primitive.",
        justification="Test.", standard=None, effort_jours=1, dependances=[])])


def test_validation_approuvee_mene_au_demonstrateur():
    assert _router_validation(
        _etat(plan=_plan(), validation_humaine=True)) == "demonstrateur"


def test_validation_refusee_arrete_l_audit():
    assert _router_validation(
        _etat(plan=_plan(), validation_humaine=False)) == "fin"


def test_validation_accordee_mais_plan_vide_arrete_l_audit():
    """Le garde-fou prime sur la validation : rien a demontrer, on sort."""
    vide = PlanMigration.model_construct(synthese="Plan indisponible.", vagues=[])
    assert _router_validation(_etat(plan=vide, validation_humaine=True)) == "fin"


def test_verification_plan_realisable_termine():
    e = _etat(verdict=VerdictDemo(plan_realisable=True, commentaire="ok"), iterations=1)
    assert _router_verification(e) == "fin"


def test_verification_plan_non_realisable_revise():
    e = _etat(verdict=VerdictDemo(plan_realisable=False, commentaire="trop couteux"), iterations=1)
    assert _router_verification(e, max_iterations=2) == "architecte"


def test_verification_s_arrete_a_la_limite_d_iterations():
    # plan toujours jugé non réalisable, mais on a atteint le plafond -> on sort
    e = _etat(verdict=VerdictDemo(plan_realisable=False, commentaire="ko"), iterations=3)
    assert _router_verification(e, max_iterations=2) == "fin"


def test_verification_sans_verdict_termine():
    assert _router_verification(_etat()) == "fin"
