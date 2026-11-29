"""Serveur MCP exposant les outils déterministes du copilote PQC.

Expose, via le SDK Model Context Protocol officiel (FastMCP), les outils
déterministes des Lots 1 à 3 (inventaire, CBOM, risque, bench, RAG). Les agents
LangGraph les consomment par un client MCP (langchain-mcp-adapters) : MCP est la
**couche d'outils** du système.

Principe inchangé : toute la cryptographie et tous les calculs sont faits ici,
dans du code déterministe déjà testé ; le modèle de langage ne fait que décider
quel outil appeler.
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from .cbom import construire_cbom as _construire_cbom
from .cbom import detecter_cles_reutilisees as _detecter_cles_reutilisees
from .cbom import valider_schema as _valider_schema
from .modeles import CryptoFinding
from .outils.analyser_x509 import analyser_x509 as _analyser_x509
from .outils.bench_pqc import bench_pqc as _bench_pqc
from .outils.scan_ssh import scan_ssh as _scan_ssh
from .outils.scan_tls_lab import scan_tls_lab as _scan_tls_lab
from .outils.semgrep_crypto import semgrep_crypto as _semgrep_crypto
from .rag import rechercher_standard as _rechercher_standard
from .score_mosca import score_mosca as _score_mosca

mcp = FastMCP("pqc-copilot")


def _vers_dicts(findings: list[CryptoFinding]) -> list[dict]:
    return [f.model_dump() for f in findings]


def _vers_findings(dicts: list[dict]) -> list[CryptoFinding]:
    return [CryptoFinding(**x) for x in dicts]


# --- Inventoriste ----------------------------------------------------------
@mcp.tool()
def analyser_x509(chemin: str) -> list[dict]:
    """Analyse les certificats X.509 (PEM) d'un fichier ou d'un répertoire."""
    return _vers_dicts(_analyser_x509(chemin))


@mcp.tool()
def scan_ssh(chemin: str) -> list[dict]:
    """Inventorie la cryptographie SSH : sshd_config, clés d'hôte, authorized_keys."""
    return _vers_dicts(_scan_ssh(chemin))


@mcp.tool()
def scan_tls_lab(chemin: str) -> list[dict]:
    """Inventorie les actifs TLS des configurations nginx (analyse statique, hors ligne)."""
    return _vers_dicts(_scan_tls_lab(chemin))


@mcp.tool()
def semgrep_crypto(chemin: str) -> list[dict]:
    """Détecte la cryptographie dans le code Python et les configurations (AST + motifs)."""
    return _vers_dicts(_semgrep_crypto(chemin))


@mcp.tool()
def detecter_cles_reutilisees(chemin: str) -> list[dict]:
    """Détecte les clés privées réutilisées entre plusieurs usages (répertoire PKI)."""
    return _vers_dicts(_detecter_cles_reutilisees(chemin))


# --- Cartographe -----------------------------------------------------------
@mcp.tool()
def construire_cbom(findings: list[dict], nom_si: str = "SI") -> dict:
    """Construit un CBOM CycloneDX 1.6 à partir d'une liste de trouvailles."""
    return _construire_cbom(_vers_findings(findings), nom_si=nom_si)


@mcp.tool()
def valider_schema(cbom: dict) -> dict:
    """Valide un CBOM contre le schéma officiel CycloneDX 1.6 (valide + erreur éventuelle)."""
    valide, erreur = _valider_schema(cbom)
    return {"valide": valide, "erreur": erreur}


# --- Analyste risque -------------------------------------------------------
@mcp.tool()
def score_mosca(findings: list[dict]) -> dict:
    """Évalue le risque quantique par actif : exposition, Mosca, priorité P0-P3, agilité."""
    return _score_mosca(_vers_findings(findings))


# --- Démonstrateur ---------------------------------------------------------
@mcp.tool()
def bench_pqc(duree: int = 2) -> dict:
    """Mesure comparative du démonstrateur TLS post-quantique (tailles DER + handshake)."""
    return _bench_pqc(duree=duree)


# --- Architecte ------------------------------------------------------------
@mcp.tool()
def rechercher_standard(requete: str, k: int = 4) -> list[dict]:
    """Recherche les k passages de standards PQC (FIPS/NIST/ANSSI) les plus proches de la requête."""
    return _rechercher_standard(requete, k=k)


def principal() -> None:
    """Point d'entrée : lance le serveur MCP en transport stdio."""
    mcp.run()


if __name__ == "__main__":
    principal()
