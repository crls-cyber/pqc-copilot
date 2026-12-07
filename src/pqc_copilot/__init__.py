"""Copilote multi-agents de migration post-quantique.

Inventaire cryptographique, CBOM CycloneDX 1.6, analyse de risque selon
l'inegalite de Mosca, plan de migration priorise et demonstrateur TLS 1.3
hybride. Les agents s'appuient sur des modeles de langue executes localement.
"""

__version__ = "1.0.0"

COMMANDES = (
    ("make reproduce",
     "rejoue toute la chaine depuis un clone vierge"),
    ("uv run python scripts/run_audit.py --si DOSSIER",
     "audite un systeme d'information et ecrit son journal"),
    ("uv run python scripts/run_audit.py --afficher-traces JOURNAL",
     "relit un journal JSONL et affiche son deroule"),
    ("make ablation",
     "campagne d'ablation : quatre configurations, trois repetitions"),
    ("make test",
     "suite de tests"),
)


def main() -> None:
    """Point d'entree de la commande `pqc-copilot`.

    Le copilote s'execute par ses scripts, qui prennent des arguments ; cette
    commande sert a les rappeler. Elle remplace le « Hello world » laisse par
    l'echafaudage initial du projet.
    """
    print(f"pqc-copilot {__version__}")
    print("Copilote multi-agents de migration post-quantique.\n")
    print("Commandes documentees :")
    largeur = max(len(c) for c, _ in COMMANDES)
    for commande, role in COMMANDES:
        print(f"  {commande:<{largeur}}  {role}")
    print("\nDocumentation : README.md, AUDIT.md, SYSTEM_CARD.md")
