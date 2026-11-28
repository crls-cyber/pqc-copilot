"""Preuve de concept : un agent (ChatOllama + outils MCP) décide et exécute.

Chaîne les deux briques déjà validées séparément : le modèle local qwen3:8b
(tool-calling) et le serveur MCP (outils). Un mini-Inventoriste reçoit sa liste
fermée d'outils, le LLM décide d'appeler `analyser_x509` sur la PKI, puis le code
exécute l'appel via MCP. Si le LLM choisit le bon outil avec le bon chemin et que
l'exécution renvoie des certificats, le pattern agent est validé.

Usage (depuis la racine) : uv run python scripts/test_agent_mcp.py
"""
import asyncio
import json
import sys

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_ollama import ChatOllama

OUTILS_INVENTORISTE = {"analyser_x509", "scan_ssh", "scan_tls_lab", "semgrep_crypto"}


async def principal() -> None:
    # 1. outils MCP (couche d'outils, choix A)
    client = MultiServerMCPClient({
        "pqc": {"command": sys.executable, "args": ["-m", "pqc_copilot.mcp_server"],
                "transport": "stdio"}
    })
    outils = await client.get_tools()
    autorises = [t for t in outils if t.name in OUTILS_INVENTORISTE]  # liste fermée
    par_nom = {t.name: t for t in autorises}

    # 2. modèle local, paramètres figés (config/experiment.yaml)
    llm = ChatOllama(model="qwen3:8b", temperature=0, num_ctx=8192, seed=42)
    llm_outils = llm.bind_tools(autorises)

    # 3. le LLM décide
    messages = [
        SystemMessage(content=(
            "Tu es l'Inventoriste d'un audit cryptographique. Tu inventories la "
            "cryptographie d'un systeme d'information en appelant les outils fournis. "
            "Tu n'inventes aucune donnee : seuls les outils produisent des faits."
        )),
        HumanMessage(content=(
            "Inventorie les certificats X.509 du repertoire data/si_billing_A/pki."
        )),
    ]
    reponse = await llm_outils.ainvoke(messages)
    print("Decision du LLM — tool_calls :")
    print(json.dumps(reponse.tool_calls, indent=2, ensure_ascii=False))

    # 4. le code execute via MCP
    if not reponse.tool_calls:
        print("ECHEC : le LLM n'a pas appele d'outil.")
        return
    tc = reponse.tool_calls[0]
    outil = par_nom.get(tc["name"])
    if outil is None:
        print(f"ECHEC : outil hors liste fermee ({tc['name']}).")
        return
    res = await outil.ainvoke(tc["args"])
    findings = [json.loads(b["text"]) for b in res]
    print(f"\nExecution via MCP : {tc['name']}({tc['args']}) -> {len(findings)} trouvailles")
    if findings:
        print("  exemple :", findings[0]["primitive"], "@", findings[0]["emplacement"])


if __name__ == "__main__":
    asyncio.run(principal())
