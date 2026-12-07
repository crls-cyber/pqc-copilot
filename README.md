# pqc-copilot

[![CI](https://github.com/crls-cyber/pqc-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/crls-cyber/pqc-copilot/actions/workflows/ci.yml)
[![Licence Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue)](LICENSE)
[![Documentation CC BY 4.0](https://img.shields.io/badge/docs-CC%20BY%204.0-blue)](LICENSE-docs)
[![Couverture ≥ 70 %](https://img.shields.io/badge/couverture-93%25-brightgreen)](#tests)

**Copilote multi-agents de migration post-quantique** : inventaire
cryptographique d'un système d'information, génération d'un CBOM CycloneDX 1.6,
analyse du risque quantique (inégalité de Mosca), plan de migration priorisé et
démonstrateur TLS 1.3 hybride sous OpenSSL 3.5.

Projet individuel n° 7 « Quantum-Ready » — cryptographie appliquée et IA
agentique.

> **Page de résultats et tableau de bord** : https://crls-cyber.github.io/pqc-copilot/

---

## Installation

Cinq commandes, depuis un clone vierge.

```bash
git clone https://github.com/crls-cyber/pqc-copilot.git && cd pqc-copilot
curl -LsSf https://astral.sh/uv/install.sh | sh        # si uv n'est pas installé
curl -fsSL https://ollama.com/install.sh | sh          # si ollama n'est pas installé
make install
make reproduce
```

`make reproduce` part de rien : environnement figé, modèles téléchargés et
vérifiés, corpus de standards contrôlé par empreinte, PKI régénérée à graine
fixe, index sémantique reconstruit, les deux variantes du système d'information
évaluées, démonstrateur post-quantique mesuré, résultats agrégés et site
regénéré.

| | Valeur observée |
|---|---|
| Durée | <!-- À COMPLÉTER : mesure sous `/usr/bin/time -v make reproduce`. L'ancienne valeur de 7 min 54 ne couvrait que la partie déterministe et précède l'ajout de l'audit du copilote à cette cible. --> |
| Mémoire requise | 8 Go au minimum, 16 Go recommandés |
| Machine de référence | Debian 13.7, 4 vCPU, 15,6 Go |

La campagne d'ablation, plus longue, se lance à part :

```bash
make ablation          # quatre configurations × trois répétitions (plusieurs heures)
```

### Prérequis

Python 3.12 (installé par `uv`), Docker, OpenSSL ≥ 3.5 pour le démonstrateur,
OpenSSH ≥ 9.9 pour la démonstration d'échange de clés hybride. Aucune API
distante, aucun abonnement : les quatre modèles sont locaux et servis par
Ollama.

---

## Ce que fait le système

Cinq agents orchestrés par LangGraph sur un état typé partagé, consommant dix
outils déterministes exposés par un serveur **MCP** :

| Agent | Rôle |
|---|---|
| Inventoriste | Recherche la cryptographie dans le code, les configurations, les certificats et les clés |
| Cartographe | Normalise les trouvailles en CBOM CycloneDX 1.6 et le valide |
| Analyste risque | Calcule l'exposition quantique et la priorité de migration (Mosca) |
| Architecte | Rédige le plan en trois vagues, sourcé sur les standards indexés |
| Démonstrateur | Monte le TLS hybride, mesure, et vérifie le plan |

**Le modèle de langage décide et explique ; le code calcule.** Aucune opération
cryptographique, aucun score, aucune métrique n'est confié au modèle.

---

## Résultats principaux

| | Variante A (développement) | Variante B (non vue) |
|---|---|---|
| Actifs plantés | 54, dont 14 cachés | 70, dont 15 cachés |
| Rappel | 100 % | **48,6 %** |
| Précision | 94,7 % | **97,1 %** |

Le copilote conserve sa justesse sur un système d'information qu'il n'a jamais
vu, mais perd la moitié de son rappel. L'analyse des causes figure dans
[`SYSTEM_CARD.md`](SYSTEM_CARD.md).

| Grandeur | Classique | Post-quantique | Rapport |
|---|---|---|---|
| Signature | ECDSA P-256 : 71 o | ML-DSA-65 : 3 309 o | ×46,8 |
| Clé d'échange | X25519 : 44 o | ML-KEM-768 : 1 206 o | ×27,4 |
| Débit de poignée de main | — | — | −23,6 % ± 1,7 |

Toutes les valeurs citées proviennent de `results/metrics.json`, et les mesures
variables sont répétées trois fois avec leur écart type.

---

## Rejouer une exécution unitaire

```bash
uv run python scripts/run_audit.py --auto --si data/si_payroll_B --modele qwen3:4b \
    --sortie results/raw/essai.json --traces traces/essai.jsonl
uv run python scripts/run_audit.py --afficher-traces traces/essai.jsonl
```

---

## Tests

```bash
make test     # 92 tests
make cov      # couverture, seuil 70 % verrouillé
```

---

## Documentation

| Document | Contenu |
|---|---|
| [`SYSTEM_CARD.md`](SYSTEM_CARD.md) | Usage prévu, capacités, limites connues, risques, résultats |
| [`docs/MODELE_DE_MENACE.md`](docs/MODELE_DE_MENACE.md) | Analyse STRIDE du copilote lui-même |
| [`AUDIT.md`](AUDIT.md) | Procédure de vérification et tolérances |
| [`AI_USAGE.md`](AI_USAGE.md) | Déclaration d'usage d'outils d'IA générative |
| [`docs/rapport.pdf`](docs/rapport.pdf) | Rapport technique |

---

## Licences

Code sous **Apache-2.0** ([`LICENSE`](LICENSE)). Documentation et données sous
**CC BY 4.0** ([`LICENSE-docs`](LICENSE-docs)). Les standards du corpus ne sont
pas redistribués : ils sont téléchargés depuis leurs sources officielles et
vérifiés par empreinte.
