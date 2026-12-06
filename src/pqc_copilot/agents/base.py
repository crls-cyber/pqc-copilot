"""Infrastructure commune des agents : modèle local, outils MCP, boucle d'exécution.

Fournit : le chargement du modèle (paramètres figés de config/experiment.yaml),
le chargement des outils via le serveur MCP (choix A), le décodage des retours
d'outils, et une boucle tool-calling générique qui journalise chaque appel et ne
renvoie au modèle qu'un **résumé** des résultats (pour tenir dans le contexte).

Robustesse (Lot 3g) : tout appel externe (modèle, outil) est borné par un
timeout via `borne()`, de sorte qu'un Ollama ou un outil figé ne bloque jamais
l'audit indéfiniment. Les agents réutilisent `borne()` pour leurs appels directs.
"""
from __future__ import annotations

import asyncio
import collections
import json
import sys
from pathlib import Path
from typing import Any

import yaml
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_ollama import ChatOllama

CONFIG_DEFAUT = "config/experiment.yaml"

# Mesure du 2026-12-06 (qwen3:4b, 4 vCPU, ~9 jetons/s) : avec le mode raisonnement
# actif, l'appel de l'Architecte a depasse 1200 s et celui du Demonstrateur a
# abouti en 1200 s tout juste. Deux agents sur cinq etaient donc colles au
# plafond. La borne est relevee a 1800 s comme filet de securite, mais le vrai
# correctif est en amont : `reasoning=False` dans creer_llm supprime le bloc de
# reflexion, inutile dans une sortie structuree validee par Pydantic.
# ATTENTION : TIMEOUT_EXEC de scripts/campagne_ablation.py plafonne l'audit
# complet a 5400 s. Cette borne doit rester nettement en dessous.
TIMEOUT_LLM = 1800.0   # s : borne d'un appel au modele (generation CPU lente)
TIMEOUT_OUTIL = 180.0  # s : borne d'un appel d'outil (les outils sont rapides)


REP_PROMPTS = Path(__file__).resolve().parent.parent / "prompts"


def charger_prompt(nom: str) -> str:
    """Charge le prompt systeme versionne d'un agent (fichier prompts/<nom>.md)."""
    return (REP_PROMPTS / f"{nom}.md").read_text(encoding="utf-8").strip()


async def borne(coro, timeout_s: float, quoi: str):
    """Borne une coroutine par un timeout ; convertit en TimeoutError lisible."""
    try:
        return await asyncio.wait_for(coro, timeout=timeout_s)
    except asyncio.TimeoutError as e:
        raise TimeoutError(f"{quoi} a depasse {timeout_s:.0f}s") from e


def charger_config(chemin: str | Path = CONFIG_DEFAUT) -> dict:
    return yaml.safe_load(Path(chemin).read_text(encoding="utf-8"))


def creer_llm(config: dict) -> ChatOllama:
    """Instancie le modèle local avec les paramètres figés (température, seed, contexte).

    Le mode raisonnement est **desactive par defaut**. Les modeles qwen3 emettent
    sinon un long bloc de reflexion en clair qui consomme l'essentiel du budget de
    generation sans rien apporter a une sortie structuree validee par Pydantic.
    Pour le reactiver, declarer sous `modele_principal` de config/experiment.yaml :
        raisonnement: true
    Declarer `raisonnement: null` omet le parametre -- utile pour un modele qui ne
    gere pas la reflexion et refuserait l'option.

    `num_predict` borne le nombre de jetons produits par appel. Il est lu sous
    `modele_principal` ; `null` retire la borne.
    """
    m = config["modele_principal"]
    params: dict[str, Any] = {
        "model": m["etiquette"], "temperature": m["temperature"],
        "num_ctx": m["num_ctx"], "seed": m["graine"],
    }
    raisonnement = m.get("raisonnement", False)  # absent => desactive
    if raisonnement is not None:
        params["reasoning"] = bool(raisonnement)
    # Borne du nombre de jetons produits. Absente, une generation qui ne se
    # termine pas consomme la totalite de TIMEOUT_LLM avant d'echouer ; declaree,
    # elle echoue plus tot et laisse un JSON tronque identifiable.
    if m.get("num_predict") is not None:
        params["num_predict"] = int(m["num_predict"])
    base = config.get("ollama", {}).get("base_url")
    if base:
        params["base_url"] = base
    return ChatOllama(**params)


def client_mcp() -> MultiServerMCPClient:
    return MultiServerMCPClient({
        "pqc": {"command": sys.executable, "args": ["-m", "pqc_copilot.mcp_server"],
                "transport": "stdio"}
    })


async def charger_outils() -> dict:
    """Charge les outils du serveur MCP, indexés par nom."""
    return {t.name: t for t in await client_mcp().get_tools()}


def decoder(res: Any) -> Any:
    """Décode un retour d'outil MCP (liste de blocs 'text' portant du JSON)."""
    if isinstance(res, list):
        return [json.loads(b["text"]) if isinstance(b, dict) and "text" in b else b for b in res]
    if isinstance(res, str):
        return json.loads(res)
    return res


def decoder_dict(res: Any) -> dict:
    """Décode un retour d'outil MCP censé porter un dict unique."""
    d = decoder(res)
    if isinstance(d, list):
        return d[0] if d and isinstance(d[0], dict) else {}
    return d if isinstance(d, dict) else {}


async def synthese(llm, systeme: str, demande: str, journal, nom_agent: str) -> str:
    """Un appel au modèle sans outil : il explique/synthétise un résultat déjà calculé."""
    rep = await borne(
        llm.ainvoke([SystemMessage(content=systeme), HumanMessage(content=demande)]),
        TIMEOUT_LLM, f"synthese({nom_agent})")
    contenu = rep.content if isinstance(rep.content, str) else str(rep.content)
    journal.message(nom_agent, "assistant", contenu)
    return contenu


def resumer(nom_outil: str, decode: Any) -> str:
    """Résumé court d'un résultat, destiné au contexte du modèle (pas les données brutes)."""
    if isinstance(decode, list):
        par_type = collections.Counter(d.get("type") for d in decode if isinstance(d, dict))
        details = f" ({dict(par_type)})" if par_type else ""
        return f"{nom_outil} : {len(decode)} trouvaille(s){details}"
    if isinstance(decode, dict):
        apercu = ", ".join(f"{k}={v}" for k, v in list(decode.items())[:4])
        return f"{nom_outil} : {apercu}"
    return f"{nom_outil} : {decode}"


async def boucle_outils(llm, outils: dict, systeme: str, demande: str,
                        journal, nom_agent: str, max_tours: int = 6) -> tuple[list, list]:
    """Boucle tool-calling : le modèle décide, le code exécute via MCP et résume.

    Renvoie (resultats_listes_concatenes, messages). Les résultats complets sont
    journalisés et collectés ; seuls des résumés retournent au modèle.
    """
    llm_outils = llm.bind_tools(list(outils.values()))
    messages: list = [SystemMessage(content=systeme), HumanMessage(content=demande)]
    collectes: list = []

    for _ in range(max_tours):
        rep = await borne(llm_outils.ainvoke(messages), TIMEOUT_LLM, f"appel LLM ({nom_agent})")
        journal.message(nom_agent, "assistant", rep.content or "(appel d'outil)")
        messages.append(rep)
        if not rep.tool_calls:
            break
        for tc in rep.tool_calls:
            outil = outils.get(tc["name"])
            if outil is None:  # hors liste fermée : refus explicite
                journal.appel_outil(nom_agent, tc["name"], tc["args"], erreur="hors liste fermee")
                messages.append(ToolMessage(content="Outil non autorise pour cet agent.",
                                            tool_call_id=tc["id"]))
                continue
            try:
                decode = decoder(await borne(outil.ainvoke(tc["args"]),
                                             TIMEOUT_OUTIL, f"outil {tc['name']}"))
            except Exception as e:  # robustesse : un outil en échec (ou timeout) n'interrompt pas l'agent
                journal.appel_outil(nom_agent, tc["name"], tc["args"], erreur=str(e))
                messages.append(ToolMessage(content=f"Erreur outil : {e}", tool_call_id=tc["id"]))
                continue
            journal.appel_outil(nom_agent, tc["name"], tc["args"], resultat=decode)
            if isinstance(decode, list):
                collectes.extend(decode)
            messages.append(ToolMessage(content=resumer(tc["name"], decode), tool_call_id=tc["id"]))

    return collectes, messages
