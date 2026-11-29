"""Teste with_structured_output de ChatOllama : le modèle remplit un Pydantic.

Pré-requis des agents Architecte (PlanMigration) et Démonstrateur (VerdictDemo).
Usage (racine) : uv run python scripts/test_structured_output.py
"""
import asyncio

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from pqc_copilot.agents.base import charger_config, creer_llm


class Avis(BaseModel):
    realisable: bool = Field(description="vrai si la migration est faisable en pratique")
    raison: str = Field(description="justification en une phrase")


async def principal() -> None:
    llm = creer_llm(charger_config())
    structure = llm.with_structured_output(Avis)
    rep = await structure.ainvoke([
        SystemMessage(content="Tu evalues la faisabilite d'une migration post-quantique."),
        HumanMessage(content=(
            "Migrer 23 actifs RSA/ECDSA vers ML-DSA-65 et X25519MLKEM768 coute "
            "x46 en taille de signature mais ne reduit le debit de handshake que de "
            "~25%. Est-ce realisable en pratique ?"
        )),
    ])
    print("type        :", type(rep).__name__)
    print("realisable  :", rep.realisable)
    print("raison      :", rep.raison)


if __name__ == "__main__":
    asyncio.run(principal())
