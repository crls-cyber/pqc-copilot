"""Tests de la grille de notation des plans (scripts/campagne_ablation.py).

Cette grille produit les chiffres de tete du §6.2 -- « la conclusion porte
explicitement sur l'apport mesure des agents ». Elle merite donc d'etre testee
comme du code de production.

Contexte des regressions verrouillees ici, mesurees le 2026-12-06 sur une sortie
reelle de qwen3:0.6b (quatre vagues, zero actif, dependances redigees comme des
phrases d'action) : ce plan obtenait 90,5 %, contre 71,4 % pour l'heuristique
deterministe qui repartit correctement les 57 actifs du SI. La grille classait un
plan inutilisable 19 points au-dessus d'un plan correct.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE / "scripts") not in sys.path:
    sys.path.insert(0, str(RACINE / "scripts"))

from campagne_ablation import designe_une_vague, noter_plan  # noqa: E402

from pqc_copilot.etat import PlanMigration, Vague  # noqa: E402


# --- Materiel de test ------------------------------------------------------

ACTIFS = (
    [{"priorite": "P0", "emplacement": f"api/p0_{i}.conf"} for i in range(15)]
    + [{"priorite": "P1", "emplacement": f"api/p1_{i}.conf"} for i in range(23)]
)
RISQUE = {"actifs": ACTIFS}

PRIORITES = {1: "P0", 2: "P1", 3: "P2", 4: "P3"}


def _vague(numero: int, *, actifs: list[str] | None = None,
           dependances: list[str] | None = None) -> Vague:
    return Vague(
        numero=numero,
        intitule=f"Vague {numero}",
        priorite=PRIORITES[numero],
        actifs=actifs if actifs is not None else [f"api/p0_{numero}.conf"],
        action="Remplacer la primitive.",
        justification="Test.",
        standard=None,
        effort_jours=1,
        dependances=(dependances if dependances is not None
                     else ([] if numero == 1 else [f"Vague {numero - 1}"])),
    )


def _plan(n: int, **kw) -> PlanMigration:
    return PlanMigration(synthese="Test.", vagues=[_vague(i, **kw) for i in range(1, n + 1)])


# --- 1. Le critere « trois vagues » est borne et penalise l'ecart ----------

def test_trois_vagues_vaut_un_pour_trois_vagues():
    assert noter_plan(_plan(3), RISQUE)["criteres"]["trois_vagues"] == 1.0


@pytest.mark.parametrize("nombre", [1, 2, 4])
def test_trois_vagues_ne_depasse_jamais_un(nombre):
    """L'ancienne formule len/3 valait 1,333 pour quatre vagues."""
    assert noter_plan(_plan(nombre), RISQUE)["criteres"]["trois_vagues"] <= 1.0


def test_penalite_symetrique_autour_de_trois():
    """Deux vagues doivent couter autant que quatre : l'ecart est ce qui compte.

    « Trois vagues » vient du sujet (Projet 7, §5, exigence 4), et le Gantt est
    genere depuis ces donnees : quatre vagues produiraient quatre barres.
    """
    deux = noter_plan(_plan(2), RISQUE)["criteres"]["trois_vagues"]
    quatre = noter_plan(_plan(4), RISQUE)["criteres"]["trois_vagues"]
    assert deux == pytest.approx(quatre)
    assert deux == pytest.approx(2 / 3)


def test_score_global_ne_depasse_jamais_cent_pour_cent():
    assert noter_plan(_plan(4), RISQUE)["score_pct"] <= 100.0


# --- 2. Une vague sans actif n'est pas « renseignee » ---------------------

def test_vague_sans_actif_n_est_pas_comptee_renseignee():
    """Une feuille de route qui ne nomme aucun actif ne migre rien.

    Choix de conception declare dans SYSTEM_CARD.md : le sujet ne l'impose pas
    explicitement, mais le critere s'intitule « vagues presentes et RENSEIGNEES ».
    """
    sans_actif = noter_plan(_plan(3, actifs=[]), RISQUE)
    assert sans_actif["criteres"]["trois_vagues"] == 0.0
    assert sans_actif["criteres"]["couverture_p0_p1"] == 0.0


# --- 3. Une dependance doit designer une vague ----------------------------

@pytest.mark.parametrize("texte, attendu", [
    ("Vague 1", True),
    ("vague n°2", True),
    ("VAGUE 3", True),
    ("Verifier les cles asymetriques post-quantiques dans les systemes actuels.", False),
    ("", False),
    ("Vague 9", False),          # hors du plan
    ("une dependance quelconque", False),
])
def test_designe_une_vague(texte, attendu):
    vagues = _plan(3).vagues
    assert designe_une_vague(texte, vagues) is attendu


def test_dependance_bavarde_ne_vaut_plus_un():
    """Le critere ne testait que la non-vacuite de la liste."""
    bavard = ["Securiser les cles asymetriques post-quantiques (ML-DSA)."]
    note = noter_plan(_plan(3, dependances=bavard), RISQUE)
    assert note["criteres"]["dependances_explicites"] == 0.0


def test_dependance_referencant_une_vague_vaut_un():
    note = noter_plan(_plan(3), RISQUE)   # dependances par defaut : « Vague N-1 »
    assert note["criteres"]["dependances_explicites"] == 1.0


# --- 4. Sous-scores de forme et de fond -----------------------------------

def test_les_sous_scores_sont_publies():
    note = noter_plan(_plan(3), RISQUE)
    assert note["score_forme_pct"] is not None
    assert note["score_fond_pct"] is not None


def test_sous_scores_separent_forme_et_fond():
    """Un plan bien forme mais sans actif doit perdre sur le fond.

    La moyenne unique laissait la forme compenser le fond : c'est ce qui avait
    place un plan sans actif a 90,5 %.
    """
    sans_actif = noter_plan(_plan(3, actifs=[]), RISQUE)
    avec_actifs = noter_plan(_plan(3), RISQUE)
    assert sans_actif["score_fond_pct"] < avec_actifs["score_fond_pct"]


# --- 5. Verrou de non-regression sur la reference -------------------------

def test_le_plan_de_reference_reste_a_71_4_pour_cent():
    """La configuration (a) ne doit pas bouger : elle est le point de comparaison.

    Trois vagues renseignees, priorites ordonnees, effort positif, dependances
    designant la vague precedente, couverture complete des P0 et P1 -- mais aucun
    champ « standard », puisque sourcer suppose une recherche semantique, donc un
    modele. Plafond structurel : 5 criteres sur 7.
    """
    plan = PlanMigration(synthese="Reference.", vagues=[
        Vague(numero=1, intitule="Retrait des primitives cassees", priorite="P0",
              actifs=[a["emplacement"] for a in ACTIFS if a["priorite"] == "P0"],
              action="Remplacer.", justification="Regle fixe.", standard=None,
              effort_jours=30, dependances=[]),
        Vague(numero=2, intitule="Migration post-quantique des asymetriques", priorite="P1",
              actifs=[a["emplacement"] for a in ACTIFS if a["priorite"] == "P1"],
              action="Basculer.", justification="Regle fixe.", standard=None,
              effort_jours=23, dependances=["Vague 1"]),
        Vague(numero=3, intitule="Modernisation et surveillance", priorite="P2",
              actifs=["api/p2_0.conf"], action="Moderniser.", justification="Regle fixe.",
              standard=None, effort_jours=1, dependances=["Vague 2"]),
    ])
    assert noter_plan(plan, RISQUE)["score_pct"] == pytest.approx(71.4)
