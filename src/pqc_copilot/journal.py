"""Journal d'audit JSONL du système multi-agents.

Consigne, horodaté (UTC, ISO 8601), chaque message d'agent et chaque appel
d'outil avec ses arguments et son résultat — exigence du sujet (« journalisation
exhaustive »). Une ligne = un objet JSON. Aucun secret n'est journalisé : les
outils ne manipulent pas de clés privées en clair.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _maintenant() -> str:
    return datetime.now(timezone.utc).isoformat()


class Journal:
    """Écrit un journal d'audit au format JSON Lines (append-only)."""

    def __init__(self, chemin: str | Path = "traces/audit.jsonl") -> None:
        self.chemin = Path(chemin)
        self.chemin.parent.mkdir(parents=True, exist_ok=True)

    def _ecrire(self, enregistrement: dict[str, Any]) -> None:
        enregistrement = {"horodatage": _maintenant(), **enregistrement}
        ligne = json.dumps(enregistrement, ensure_ascii=False, default=str)
        with self.chemin.open("a", encoding="utf-8") as f:
            f.write(ligne + "\n")

    def message(self, agent: str, role: str, contenu: str) -> None:
        """Journalise un message (décision ou explication d'un agent)."""
        self._ecrire({"type": "message", "agent": agent, "role": role, "contenu": contenu})

    def appel_outil(self, agent: str, outil: str, arguments: dict,
                    resultat: Any = None, erreur: str | None = None) -> None:
        """Journalise un appel d'outil : arguments, et résultat ou erreur."""
        enr: dict[str, Any] = {"type": "appel_outil", "agent": agent,
                               "outil": outil, "arguments": arguments}
        if erreur is not None:
            enr["erreur"] = erreur
        else:
            enr["resultat"] = resultat
        self._ecrire(enr)

    def lire(self) -> list[dict]:
        """Relit le journal (utile pour les tests et l'audit)."""
        if not self.chemin.exists():
            return []
        return [json.loads(l) for l in self.chemin.read_text(encoding="utf-8").splitlines() if l.strip()]
