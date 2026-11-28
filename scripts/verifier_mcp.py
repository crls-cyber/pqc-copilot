"""Vérifie le serveur MCP : liste les outils exposés et en exécute un.

Réalise le choix (A) de bout en bout : un client MCP (langchain-mcp-adapters)
lance le serveur `pqc_copilot.mcp_server` en stdio, découvre ses outils, puis
appelle réellement `analyser_x509` sur la PKI du SI fictif. Si ce script
affiche les 8 outils et un nombre de certificats > 0, MCP est « dans la boucle ».

Usage (depuis la racine du dépôt) :
    uv run python scripts/verifier_mcp.py
"""
import asyncio
import json
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient

ATTENDUS = {
    "analyser_x509", "scan_ssh", "scan_tls_lab", "semgrep_crypto",
    "construire_cbom", "valider_schema", "score_mosca", "bench_pqc",
}


async def principal() -> None:
    client = MultiServerMCPClient({
        "pqc": {
            "command": sys.executable,
            "args": ["-m", "pqc_copilot.mcp_server"],
            "transport": "stdio",
        }
    })
    outils = await client.get_tools()
    noms = {t.name for t in outils}
    print("Outils MCP exposés :", ", ".join(sorted(noms)))

    manquants = ATTENDUS - noms
    print("Tous les outils attendus présents :", not manquants,
          f"(manquants: {sorted(manquants)})" if manquants else "")

    par_nom = {t.name: t for t in outils}
    res = await par_nom["analyser_x509"].ainvoke({"chemin": "data/si_billing_A/pki"})
    # ainvoke renvoie une liste de blocs de contenu MCP ; chaque bloc 'text'
    # porte le JSON d'un CryptoFinding.
    findings = [json.loads(b["text"]) for b in res]
    print(f"Appel MCP analyser_x509(pki) -> {len(findings)} certificat(s)")
    if findings:
        print("  exemple :", findings[0]["primitive"], "@", findings[0]["emplacement"])


if __name__ == "__main__":
    asyncio.run(principal())
