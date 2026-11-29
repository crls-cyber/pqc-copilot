"""Test rapide du RAG : quelques requetes, top-k passages."""
from pqc_copilot.rag import rechercher_standard

REQUETES = [
    "hybridation ML-KEM pour l'echange de cles",
    "taille des signatures ML-DSA-65",
    "transition post-quantique de TLS 1.3",
]


def principal() -> None:
    for q in REQUETES:
        print(f"\n### {q}")
        for r in rechercher_standard(q, k=3):
            extrait = " ".join(r["extrait"].split())[:150]
            print(f"[{r['score']:.3f}] {r['source']} p.{r['page']}")
            print(f"    {extrait}...")


if __name__ == "__main__":
    principal()
