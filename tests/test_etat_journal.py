"""Tests de l'état partagé typé et du journal JSONL."""
import json

from pqc_copilot.etat import EtatAudit, PlanMigration, Vague, VerdictDemo
from pqc_copilot.journal import Journal
from pqc_copilot.modeles import CryptoFinding


# --- état ------------------------------------------------------------------
def test_etat_initial_minimal():
    e = EtatAudit(chemin_si="data/si_billing_A")
    assert e.chemin_si == "data/si_billing_A"
    assert e.findings == []
    assert e.cbom is None
    assert e.validation_humaine is False
    assert e.iterations == 0


def test_etat_se_complete():
    e = EtatAudit(chemin_si="x")
    e.findings = [CryptoFinding(type="algorithm", primitive="RSA-2048", emplacement="a", outil="t")]
    e.cbom = {"bomFormat": "CycloneDX"}
    e.cbom_valide = True
    assert len(e.findings) == 1
    assert e.cbom_valide is True


def test_plan_migration_valide():
    plan = PlanMigration(
        synthese="Migrer les asymétriques en priorité.",
        vagues=[Vague(numero=1, intitule="Signatures", priorite="P1",
                      actifs=["pki/root-ca.crt"], action="passer à ML-DSA-65",
                      justification="cassé par Shor", effort_jours=5,
                      dependances=[], standard="FIPS 204")],
    )
    assert plan.vagues[0].priorite == "P1"
    assert plan.vagues[0].standard == "FIPS 204"
    # round-trip JSON (sortie structurée sérialisable)
    assert PlanMigration.model_validate_json(plan.model_dump_json()).synthese == plan.synthese


def test_verdict_demo():
    v = VerdictDemo(plan_realisable=True, commentaire="handshake hybride établi", mesures={"cps": 1800})
    assert v.plan_realisable is True
    assert v.mesures["cps"] == 1800


# --- journal ---------------------------------------------------------------
def test_journal_message_et_appel(tmp_path):
    j = Journal(chemin=tmp_path / "audit.jsonl")
    j.message(agent="Inventoriste", role="assistant", contenu="Je lance les scanners.")
    j.appel_outil(agent="Inventoriste", outil="analyser_x509",
                  arguments={"chemin": "pki"}, resultat=[{"primitive": "RSA-2048"}])
    lignes = j.lire()
    assert len(lignes) == 2
    assert lignes[0]["type"] == "message" and lignes[0]["agent"] == "Inventoriste"
    assert lignes[1]["type"] == "appel_outil" and lignes[1]["outil"] == "analyser_x509"
    # tout est horodaté
    assert all("horodatage" in e for e in lignes)


def test_journal_consigne_une_erreur(tmp_path):
    j = Journal(chemin=tmp_path / "audit.jsonl")
    j.appel_outil(agent="Cartographe", outil="valider_schema",
                  arguments={"cbom": {}}, erreur="schéma invalide")
    e = j.lire()[0]
    assert e["erreur"] == "schéma invalide"
    assert "resultat" not in e


def test_journal_lignes_sont_du_json_valide(tmp_path):
    chemin = tmp_path / "audit.jsonl"
    j = Journal(chemin=chemin)
    j.message(agent="Analyste", role="assistant", contenu="P0 = 15 actifs")
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        json.loads(ligne)  # ne lève pas
