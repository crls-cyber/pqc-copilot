# Déclaration d'usage d'outils d'IA générative

> Projet individuel n° 7 — Quantum-Ready — `pqc-copilot`
> Annexe A du sujet : « Les assistants de programmation sont autorisés et
> déclarés dans `AI_USAGE.md`. L'étudiant demeure responsable de l'intégralité
> du contenu déposé. »

---

## 1. Outil utilisé

**Claude** (Anthropic), employé comme assistant de conception et de
programmation tout au long du projet, à travers une suite de sessions de
travail conversationnelles.

Cet usage est à distinguer nettement des modèles **embarqués dans le projet**,
qui sont tout autres : `qwen3:8b`, `qwen3:4b`, `qwen3:0.6b` et
`nomic-embed-text`, tous locaux, servis par Ollama, sans abonnement ni API
distante, conformément aux contraintes du sujet. Aucun modèle distant
n'intervient dans l'exécution du copilote, ni dans `make reproduce`.

---

## 2. Ce que l'assistant a produit

De façon transparente : **la majeure partie du code et de la documentation a
été rédigée par l'assistant**, sur la base d'échanges de conception.

| Domaine | Nature de la contribution |
|---|---|
| Outils déterministes | Conception et rédaction des analyseurs (X.509, SSH, configuration TLS, analyse AST du code Python), du générateur de CBOM, du score de Mosca et de l'évaluation rappel/précision |
| Systèmes d'information fictifs | Conception du scénario, choix et répartition des actifs cryptographiques, rédaction des fichiers et des vérités terrain des variantes A et B |
| Système multi-agents | Serveur MCP, cinq agents, orchestrateur LangGraph, état typé, journal, RAG, couche de robustesse |
| Démonstrateur | Dockerfile, scripts de génération de certificats et de chaîne, banc de mesure, démonstration SSH hybride |
| Chaîne de reproduction | `Makefile`, scripts d'évaluation, de capture d'environnement, d'agrégation et de répétition des mesures |
| Campagne d'ablation | Script de campagne et grille de notation des plans |
| Prompts système | Rédaction des cinq prompts et de leur journal de versions |
| Documentation | Journaux de bord, modèle de menaces, carte du système, procédure d'audit, rapport technique, README |

---

## 3. Ce que l'auteur a fait

L'assistant n'avait **aucun accès** à la machine de travail. Toutes les
commandes ont été exécutées par l'auteur, qui en a transmis les sorties.

| Domaine | Rôle de l'auteur |
|---|---|
| Environnement | Installation et configuration de la VM Debian 13, de Docker, d'uv, d'Ollama et des modèles |
| Exécution | Lancement de l'intégralité des commandes, des tests, des campagnes de mesure et des exécutions du copilote |
| Vérification | Contrôle de chaque sortie, transmission des résultats réels — y compris ceux qui contredisaient les prédictions de l'assistant |
| Décisions | Arbitrages de périmètre et de conception : scénario des SI, ordre des travaux, ampleur de la variante B, choix de corriger ou de documenter chaque défaut |
| Intégrité des transferts | Vérification par empreinte SHA-256 de chaque fichier transmis avant son installation |
| Dépôt | Tous les commits et toutes les publications |

---

## 4. Méthode de travail, et ce qu'elle a produit

Une règle a été tenue de bout en bout : **ne rien affirmer sans l'avoir
vérifié**. Avant d'écrire du code appelant un module existant, ses signatures
réelles étaient lues ; avant d'affirmer une capacité d'OpenSSL, elle était
interrogée sur la machine ; avant de corriger un comportement, il était
reproduit.

Cette discipline a mis au jour des défauts qu'une rédaction confiante aurait
laissés passer, et qui figurent au rapport :

- Un **ordonnancement fautif** dans la chaîne de reproduction mesurait une
  chaîne de certificats construite lors d'une session antérieure, et aurait
  produit des résultats silencieusement incomplets chez un auditeur.
- Le **nom de la variante A était écrit en dur** dans le code d'évaluation,
  rendant tout appariement impossible sur un autre système d'information.
- La **liste des répertoires analysés** était figée, rendant invisible un
  module métier entier.
- Les prédictions chiffrées de l'assistant se sont révélées **fausses à
  plusieurs reprises** — rappel attendu à 56 % contre 52,9 % mesurés, durée
  d'exécution annoncée à 18 minutes contre 33 min 36 s réelles. Les chiffres
  publiés sont les chiffres mesurés.
- Plus grave que les prédictions : l'assistant a **cité de mémoire, à tort, des
  valeurs déjà mesurées**, à six reprises au cours de la séance du 7 décembre,
  en les présentant comme des faits plutôt qu'en les relisant dans les
  fichiers de résultats. Chaque erreur a été détectée en confrontant
  l'affirmation au fichier, jamais par l'assistant lui-même. C'est la raison
  pour laquelle les décomptes publiés dans `SYSTEM_CARD.md` sont désormais
  accompagnés de la commande qui les recalcule.
- Un diagnostic erroné a également été produit et corrigé le même jour : un
  ralentissement d'un facteur 1,7 du banc a d'abord été attribué à une
  contention de processeur, alors qu'il provenait de l'état d'alimentation de
  la machine hôte. L'hypothèse a été réfutée par la mesure, puis la cause réelle
  établie par une mesure contrôlée batterie contre secteur.

Une erreur de méthode a également été commise puis corrigée : la première
vérité terrain de la variante B suivait des conventions différentes de celles
de la variante A, ce qui mesurait la rédaction de la référence autant que la
capacité des outils. Les deux mesures, avant et après alignement, sont
publiées avec leur explication.

---

## 5. Responsabilité

L'auteur demeure responsable de l'intégralité du contenu déposé : code,
données, mesures, documentation et conclusions. Chaque résultat publié a été
obtenu par une exécution réelle sur la machine décrite dans
`results/ENVIRONMENT.json`, et chaque valeur citée dans la documentation
renvoie à `results/metrics.json`.
