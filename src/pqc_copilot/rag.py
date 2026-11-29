"""RAG sur les standards PQC : extraction, decoupage, index local, recherche.

Construit un index semantique local (NumPy) a partir des PDF de reference
(data/standards/) et expose rechercher_standard() pour sourcer les
recommandations de l'Architecte sur un passage de standard reel.

"le LLM decide et explique, le code calcule" : embeddings et similarite sont
du calcul deterministe ; seule la formulation de la requete vient du modele.
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path

import numpy as np
from langchain_ollama import OllamaEmbeddings
from pypdf import PdfReader

from pqc_copilot.agents.base import charger_config

REP_STANDARDS = Path("data/standards")
REP_INDEX = REP_STANDARDS / "index"
F_VECTEURS = REP_INDEX / "vecteurs.npy"
F_PASSAGES = REP_INDEX / "passages.jsonl"

TAILLE_PASSAGE = 1000   # caracteres vises par passage
RECOUVREMENT = 150      # recouvrement entre passages consecutifs


# ---------- Extraction ----------

def extraire_pages(chemin: Path) -> list[tuple[int, str]]:
    """[(num_page, texte)] pour un PDF ; pages vides ignorees."""
    lecteur = PdfReader(str(chemin))
    pages: list[tuple[int, str]] = []
    for i, page in enumerate(lecteur.pages, start=1):
        texte = (page.extract_text() or "").strip()
        if texte:
            pages.append((i, texte))
    return pages


# ---------- Decoupage ----------

def _nettoyer(texte: str) -> str:
    texte = re.sub(r"-\n(\w)", r"\1", texte)   # recolle les mots coupes
    texte = re.sub(r"[ \t]+", " ", texte)
    texte = re.sub(r"\n{2,}", "\n\n", texte)
    return texte.strip()


def decouper(texte: str, taille: int = TAILLE_PASSAGE,
             recouvrement: int = RECOUVREMENT) -> list[str]:
    """Passages ~`taille` caracteres, recouvrement, sans couper un mot."""
    texte = _nettoyer(texte)
    if len(texte) <= taille:
        return [texte] if texte else []
    passages: list[str] = []
    debut = 0
    while debut < len(texte):
        fin = min(debut + taille, len(texte))
        if fin < len(texte):
            espace = texte.rfind(" ", debut + taille - recouvrement, fin)
            if espace > debut:
                fin = espace
        extrait = texte[debut:fin].strip()
        if extrait:
            passages.append(extrait)
        if fin >= len(texte):
            break
        debut = max(fin - recouvrement, debut + 1)
    return passages


def construire_passages(rep: Path = REP_STANDARDS) -> list[dict]:
    """Passages de tous les PDF du dossier, avec source + page."""
    passages: list[dict] = []
    for pdf in sorted(rep.glob("*.pdf")):
        for num_page, texte in extraire_pages(pdf):
            for j, extrait in enumerate(decouper(texte)):
                passages.append({
                    "id": f"{pdf.stem}#p{num_page}#{j}",
                    "source": pdf.name,
                    "page": num_page,
                    "texte": extrait,
                })
    return passages


# ---------- Embeddings ----------

def _embeddings(config: dict | None = None) -> OllamaEmbeddings:
    config = config or charger_config()
    kw: dict = {"model": config["embeddings"]["etiquette"]}
    base = config.get("ollama", {}).get("base_url")
    if base:
        kw["base_url"] = base
    return OllamaEmbeddings(**kw)


def _normaliser(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return v / n


# ---------- Index ----------

def construire_index(rep: Path = REP_STANDARDS, config: dict | None = None,
                     verbeux: bool = True) -> int:
    """Extrait, decoupe, vectorise, ecrit l'index. Renvoie le nb de passages."""
    passages = construire_passages(rep)
    if not passages:
        raise RuntimeError(f"Aucun passage extrait depuis {rep}/*.pdf")
    emb = _embeddings(config)
    vecteurs = np.asarray(emb.embed_documents([p["texte"] for p in passages]),
                          dtype=np.float32)
    vecteurs = _normaliser(vecteurs)
    REP_INDEX.mkdir(parents=True, exist_ok=True)
    np.save(F_VECTEURS, vecteurs)
    with F_PASSAGES.open("w", encoding="utf-8") as f:
        for p in passages:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    if verbeux:
        for src, n in sorted(collections.Counter(p["source"] for p in passages).items()):
            print(f"  {src}: {n} passages")
        print(f"Index ecrit : {len(passages)} passages, dim={vecteurs.shape[1]}")
    return len(passages)


def charger_index() -> tuple[np.ndarray, list[dict]]:
    if not (F_VECTEURS.exists() and F_PASSAGES.exists()):
        raise FileNotFoundError(
            "Index absent. Construire d'abord : uv run python -m pqc_copilot.rag")
    vecteurs = np.load(F_VECTEURS)
    passages = [json.loads(l) for l in
                F_PASSAGES.read_text(encoding="utf-8").splitlines() if l.strip()]
    return vecteurs, passages


_CACHE: dict = {}


def rechercher_standard(requete: str, k: int = 4, config: dict | None = None) -> list[dict]:
    """Les k passages de standards les plus proches de `requete`.

    Chaque element : {source, page, extrait, score}. Similarite cosinus sur
    embeddings nomic-embed-text normalises.
    """
    if "vecteurs" not in _CACHE:
        _CACHE["vecteurs"], _CACHE["passages"] = charger_index()
    vecteurs, passages = _CACHE["vecteurs"], _CACHE["passages"]
    q = np.asarray(_embeddings(config).embed_query(requete), dtype=np.float32)
    q = q / (float(np.linalg.norm(q)) or 1.0)
    scores = vecteurs @ q
    meilleurs = np.argsort(-scores)[:k]
    return [{
        "source": passages[i]["source"],
        "page": passages[i]["page"],
        "extrait": passages[i]["texte"],
        "score": round(float(scores[i]), 4),
    } for i in meilleurs]


if __name__ == "__main__":
    construire_index()
