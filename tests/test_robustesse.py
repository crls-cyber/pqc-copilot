"""Tests d'injection de fautes (Lot 3g) : le systeme degrade proprement.

Verifie, sans pytest-asyncio (on pilote les coroutines via asyncio.run) :
- le bornage par timeout (borne) ;
- la resilience de boucle_outils a un outil qui echoue ;
- les replis a sortie-structuree de l'Architecte et du Demonstrateur.
"""
from __future__ import annotations

import asyncio
import json
import types

import pytest

from pqc_copilot.agents import architecte, base, demonstrateur
from pqc_copilot.etat import EtatAudit, PlanMigration, VerdictDemo
from pqc_copilot.journal import Journal


def _journal(tmp_path) -> Journal:
    return Journal(chemin=tmp_path / "robustesse.jsonl")


# --- borne : timeout ---------------------------------------------------------

def test_borne_leve_timeout():
    async def lent():
        await asyncio.sleep(5)
    with pytest.raises(TimeoutError):
        asyncio.run(base.borne(lent(), 0.01, "op lente"))


def test_borne_laisse_passer_resultat():
    async def rapide():
        return 42
    assert asyncio.run(base.borne(rapide(), 1.0, "op rapide")) == 42


# --- boucle_outils : un outil qui echoue n'interrompt pas l'agent ------------

class _OutilQuiLeve:
    async def ainvoke(self, args):
        raise RuntimeError("panne simulee")


class _LLMUnAppel:
    """Emet un appel d'outil au 1er tour, puis plus rien (arrete la boucle)."""

    def __init__(self):
        self._tours = 0

    def bind_tools(self, outils):
        return self

    async def ainvoke(self, messages):
        self._tours += 1
        if self._tours == 1:
            return types.SimpleNamespace(
                content="", tool_calls=[{"name": "outil_casse", "args": {}, "id": "1"}])
        return types.SimpleNamespace(content="fini", tool_calls=[])


def test_boucle_outils_resiste_outil_en_echec(tmp_path):
    journal = _journal(tmp_path)
    outils = {"outil_casse": _OutilQuiLeve()}
    collectes, _ = asyncio.run(base.boucle_outils(
        _LLMUnAppel(), outils, "sys", "demande", journal, "Test"))
    erreurs = [e for e in journal.lire()
               if e.get("type") == "appel_outil" and "erreur" in e]
    assert erreurs, "l'erreur de l'outil doit etre journalisee"
    assert collectes == []


# --- repli sortie-structuree -------------------------------------------------

class _LLMStructureKO:
    """with_structured_output(...).ainvoke(...) leve toujours (JSON invalide simule)."""

    def with_structured_output(self, modele):
        async def _ainvoke(messages):
            raise ValueError("sortie structuree invalide (simulee)")
        return types.SimpleNamespace(ainvoke=_ainvoke)


def test_architecte_repli_sur_echec(tmp_path):
    journal = _journal(tmp_path)
    etat = EtatAudit(chemin_si="x", analyse_risque={"resume": {}, "actifs": []})
    plan = asyncio.run(architecte.architecturer(etat, {}, _LLMStructureKO(), journal))
    assert isinstance(plan, PlanMigration)
    assert plan.vagues == []
    assert "indisponible" in plan.synthese.lower()


class _OutilBench:
    async def ainvoke(self, args):
        return [{"type": "text", "text": json.dumps({"surcouts": {"signature_pct": 47.3}})}]


def test_demonstrateur_repli_conserve_mesures(tmp_path):
    journal = _journal(tmp_path)
    etat = EtatAudit(chemin_si="x")
    verdict = asyncio.run(demonstrateur.demontrer(
        etat, {"bench_pqc": _OutilBench()}, _LLMStructureKO(), journal))
    assert isinstance(verdict, VerdictDemo)
    assert verdict.plan_realisable is False
    assert verdict.mesures == {"signature_pct": 47.3}  # mesures reelles conservees
