"""Test du RAG via MCP : appelle rechercher_standard a travers le serveur."""
import asyncio
from pqc_copilot.agents.base import charger_outils, decoder


async def main():
    outils = await charger_outils()
    res = decoder(await outils["rechercher_standard"].ainvoke(
        {"requete": "hybridation ML-KEM TLS", "k": 2}))
    for p in res:
        print(f"[{p['score']:.3f}] {p['source']} p.{p['page']}")


if __name__ == "__main__":
    asyncio.run(main())
