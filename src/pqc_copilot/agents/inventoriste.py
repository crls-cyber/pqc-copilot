"""Agent Inventoriste : recherche la cryptographie du SI via les quatre scanners.

Liste fermée d'outils : analyser_x509, scan_ssh, scan_tls_lab, semgrep_crypto.
Le modèle décide des appels (quel outil, quel emplacement) ; le code agrège et
dédoublonne les trouvailles, qu'il renvoie comme CryptoFinding pour l'état.
"""
from __future__ import annotations

from ..modeles import CryptoFinding
from .base import boucle_outils

OUTILS = {"analyser_x509", "scan_ssh", "scan_tls_lab", "semgrep_crypto",
          "detecter_cles_reutilisees"}

# Prompt système versionné (toute modification est suivie par git).
SYSTEME = (
    "Tu es l'Inventoriste d'un audit cryptographique post-quantique. Ta mission : "
    "inventorier TOUTE la cryptographie d'un systeme d'information en appelant les "
    "outils fournis, sans jamais inventer de donnee (seuls les outils produisent "
    "des faits). Appelle chaque outil sur l'emplacement adapte. Quand les cinq "
    "outils ont ete lances, arrete-toi."
)


def _demande(chemin_si: str) -> str:
    return (
        f"Inventorie la cryptographie du SI situe dans « {chemin_si} ».\n"
        f"Structure :\n"
        f"- {chemin_si}/pki : certificats X.509  -> analyser_x509\n"
        f"- {chemin_si}/ssh : configuration et cles SSH  -> scan_ssh\n"
        f"- {chemin_si}/nginx : configuration TLS  -> scan_tls_lab\n"
        f"- {chemin_si} : code applicatif et configurations  -> semgrep_crypto\n"
        f"- {chemin_si}/pki : cles privees reutilisees  -> detecter_cles_reutilisees\n"
        f"Appelle les cinq outils, chacun sur le bon emplacement."
    )


async def inventorier(etat, outils_tous: dict, llm, journal) -> list[CryptoFinding]:
    """Exécute l'Inventoriste et renvoie les trouvailles dédoublonnées."""
    outils = {n: t for n, t in outils_tous.items() if n in OUTILS}  # liste fermée
    collectes, _ = await boucle_outils(
        llm, outils, SYSTEME, _demande(etat.chemin_si), journal, "Inventoriste",
    )
    vus: set = set()
    findings: list[CryptoFinding] = []
    for d in collectes:
        if not isinstance(d, dict):
            continue
        cle = (d.get("type"), d.get("primitive"), d.get("emplacement"))
        if cle in vus:
            continue
        vus.add(cle)
        try:
            findings.append(CryptoFinding(**d))
        except Exception:
            continue  # une trouvaille malformée n'interrompt pas l'inventaire
    return findings
