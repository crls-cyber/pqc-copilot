"""Modèles de données partagés par les outils déterministes."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AssetType = Literal["algorithm", "certificate", "protocol", "related-crypto-material"]


class CryptoFinding(BaseModel):
    """Un actif cryptographique découvert par un outil déterministe."""

    type: AssetType
    primitive: str
    emplacement: str
    outil: str
    details: dict = Field(default_factory=dict)
