"""Tests des routeurs de l'orchestrateur (logique de flux, sans LLM ni LangGraph)."""
from pqc_copilot.etat import EtatAudit, VerdictDemo
from pqc_copilot.orchestrateur import _router_validation, _router_verification


def _etat(**kw):
    return EtatAudit(chemin_si="data/si_billing_A", **kw)


def test_validation_approuvee_mene_au_demonstrateur():
    assert _router_validation(_etat(validation_humaine=True)) == "demonstrateur"


def test_validation_refusee_arrete_l_audit():
    assert _router_validation(_etat(validation_humaine=False)) == "fin"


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
