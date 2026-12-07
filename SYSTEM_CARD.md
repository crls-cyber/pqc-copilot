# Carte du système — `pqc-copilot`

> Projet individuel n° 7 — Quantum-Ready
> Exigence §6.6 du sujet : usage prévu, capacités, limites connues, risques,
> modèles et données utilisés, résultats principaux.
> Toutes les valeurs citées ici proviennent de `results/metrics.json`, régénéré
> par `make reproduce`.

---

## 1. Usage prévu

`pqc-copilot` est un **copilote d'inventaire cryptographique et de migration
post-quantique**. Il parcourt un système d'information, recense ses actifs
cryptographiques, les décrit dans un CBOM CycloneDX 1.6, évalue leur exposition
au risque quantique selon l'inégalité de Mosca, propose une feuille de route de
migration en trois vagues appuyée sur les standards, et démontre la cible sur un
serveur TLS 1.3 hybride.

Il s'adresse à une personne compétente en sécurité, à qui il fait gagner du
temps de collecte et de mise en forme. **Il ne remplace pas un audit.** Son
rappel chute de moitié sur un système d'information qu'il n'a jamais vu
(section 5) : un inventaire qu'il produit doit être considéré comme un point de
départ, jamais comme un état exhaustif.

### Usages explicitement déconseillés

- Établir qu'un système d'information est conforme ou complet.
- L'exécuter sur un système tiers sans autorisation écrite : scanner un système
  sans autorisation peut constituer une infraction (art. 323-1 du Code pénal).
- S'appuyer sur son plan de migration sans relecture humaine.

---

## 2. Capacités

| Capacité | Portée |
|---|---|
| Inventaire cryptographique | Code Python, configurations nginx et SSH, certificats X.509, clés, dépendances déclarées |
| CBOM | CycloneDX 1.6, validé contre le schéma officiel |
| Analyse de risque | Exposition quantique (Shor, Grover), statut classique, inégalité de Mosca sur deux horizons, crypto-agilité par actif |
| Plan de migration | Trois vagues priorisées, avec effort estimé, dépendances et référence normative |
| Démonstrateur | TLS 1.3 `X25519MLKEM768`, signatures ML-DSA-65 et SLH-DSA, chaîne de certificats ML-DSA à trois niveaux, échange SSH hybride |
| Mesures | Tailles de clés, signatures et certificats, débit de poignée de main, temps par opération |

### Architecture

Cinq agents orchestrés par LangGraph sur un état typé partagé :
Inventoriste, Cartographe, Analyste risque, Architecte, Démonstrateur. Les dix
outils déterministes sont exposés par un serveur MCP. Une boucle de vérification
renvoie le plan à l'Architecte si la démonstration le juge irréalisable, bornée
à deux itérations. Un rappel de validation humaine est appelé avant toute action
du Démonstrateur.

**Principe structurant : le modèle de langage décide et explique, le code
calcule.** Aucune opération cryptographique, aucun score, aucune métrique n'est
confié au modèle.

---

## 3. Modèles et données

### Modèles

| Rôle | Étiquette | Empreinte | Taille |
|---|---|---|---|
| Principal | `qwen3:8b` | `500a1f067a9f` | 5,2 Go |
| Ablation, machine 8 Go | `qwen3:4b` | `359d7dd4bcda` | 2,5 Go |
| Intégration continue | `qwen3:0.6b` | `7df6b6e09427` | 522 Mo |
| Plongements (RAG) | `nomic-embed-text` | `0a109f422b47` | 274 Mo |

Tous servis localement par Ollama, en mode processeur, sans GPU ni abonnement.
Paramètres figés dans `config/experiment.yaml` : température 0, graine 42,
contexte 8 192 jetons.

### Données

**Systèmes d'information fictifs, construits pour le projet.** La variante A
(facturation) porte 54 actifs dont 14 cachés ; la variante B (paie) en porte 70
dont 15 cachés, répartis sur six mécanismes de masquage. Chacune est accompagnée
d'une vérité terrain exhaustive.

**Corpus de standards** — six documents, téléchargés automatiquement et vérifiés
par empreinte : FIPS 203, 204 et 205, NIST IR 8547, l'avis de l'ANSSI sur la
migration post-quantique (suivi 2023) et ANSSI-FT-11 sur la transition
post-quantique de TLS 1.3. Découpés en 688 passages indexés en dimension 768.

**Aucune donnée personnelle, aucun secret réel.** Les PKI et les clés sont
régénérées localement et ne sont jamais versionnées.

---

## 4. Résultats principaux

### Inventaire

| | Variante A (développement) | Variante B (non vue) |
|---|---|---|
| Actifs plantés | 54, dont 14 cachés | 70, dont 15 cachés |
| Trouvailles | 57 | 35 |
| Rappel | 100 % | 48,6 % |
| Rappel sur actifs cachés | 100 % | 40,0 % |
| Précision | 94,7 % | 97,1 % |
| CBOM validé au schéma 1.6 | oui | oui |

### Coût du post-quantique

| Grandeur | Classique | Post-quantique | Rapport |
|---|---|---|---|
| Signature | ECDSA P-256 : 71 o | ML-DSA-65 : 3 309 o | ×46,8 |
| Clé d'échange | X25519 : 44 o | ML-KEM-768 : 1 206 o | ×27,4 |
| Certificat | ECDSA : 396 o | ML-DSA-65 : 5 520 o | ×13,9 |
| Message `Certificate` | — | chaîne à trois niveaux : 11 144 o | ×2,0 |
| Débit de poignée de main | — | — | −23,6 % ± 1,7 |

Le surcoût en taille est d'un ordre de grandeur ; le surcoût en temps reste
modéré, et il provient surtout de la **signature**, non de l'échange de clés.
Toutes les mesures variables sont répétées trois fois et publiées avec leur
écart type.

### Étude d'ablation

> **Section à compléter** : la campagne des quatre configurations tourne au
> moment de la rédaction. Les résultats seront repris de
> `results/raw/ablation.json`.

La référence déterministe sans modèle de langage obtient **71,4 %** sur la
grille de notation du plan : elle remplit parfaitement les cinq critères qu'une
règle fixe peut satisfaire — trois vagues, priorités ordonnées, effort estimé,
dépendances, couverture des actifs urgents — et **zéro sur les deux critères de
sourcing**, une règle ne sachant pas citer un passage de standard. C'est la
barre que les agents doivent franchir.

---

## 5. Limites connues

**L'inventaire généralise mal.** Sur un système d'information non vu pendant le
développement, le rappel tombe de 100 % à 48,6 %, tandis que la précision se
maintient à 97,1 %. Autrement dit : ce que l'outil reconnaît, il le qualifie
correctement ; ce qu'il ne connaît pas, il l'ignore **en silence**. C'est le
comportement le plus dangereux des deux, car il produit un CBOM d'apparence
propre sur un périmètre amputé.

Les trente-six actifs manqués se répartissent en quatre causes :

| Cause | Actifs |
|---|---|
| Primitive hors du catalogue de l'analyseur (Argon2id, HKDF, ChaCha20-Poly1305, scrypt, AES-CCM, CMAC, RSA-PSS, RIPEMD-160) | 9 |
| Seul le premier élément d'une liste de suites ou d'algorithmes est lu | 7 |
| Format de configuration non reconnu | 6 |
| Directive non modélisée, dépendance hors liste connue, clé isolée, secret sous une autre forme | 9 |
| Module métier hors de la liste de répertoires — **corrigé** le 6 décembre | 5 |

La cause de fond est que l'analyseur **énumère des motifs appris**, il ne
raisonne pas sur la cryptographie.

**Le modèle n'est pas strictement déterministe**, même à température nulle et
graine fixe. Toute mesure qui en dépend est répétée trois fois.

**Les temps par opération sont dispersés**, jusqu'à 25 % d'amplitude sur les
vérifications, le banc effectuant trop peu d'itérations. Ils sont publiés avec
leur écart type.

**La démonstration SSH dépend de l'OpenSSH de la machine hôte** (version 9.9 au
minimum) et non du conteneur. Sur une distribution plus ancienne, elle est
sautée avec un message explicite.

**L'installeur d'Ollama ne vérifie pas l'empreinte** du binaire qu'il télécharge.

---

## 6. Risques

Le modèle de menaces complet, selon la méthode STRIDE, se trouve dans
[`docs/MODELE_DE_MENACE.md`](docs/MODELE_DE_MENACE.md). Il traite les trois
menaces nommées par le sujet — injection de consignes dans un agent, donnée
piégée renvoyée par un outil, appel d'outil halluciné — ainsi que les six
catégories STRIDE, avec pour chaque contre-mesure la façon dont elle est
vérifiée et le risque qui subsiste.

Les risques explicitement **acceptés** y sont nommés : appartenance au groupe
`docker`, jeton GitHub stocké en clair, portée de l'autorisation Zenodo,
absence de vérification d'empreinte à l'installation d'Ollama. Aucun ne serait
acceptable hors d'une machine virtuelle dédiée à un projet pédagogique.

La limite la plus sérieuse de cette analyse est qu'**aucune campagne d'injection
de consignes n'a été menée** : la contre-mesure principale est une propriété de
conception, lisible dans le code et les traces, mais non éprouvée par
l'attaque.

---

## 7. Reproductibilité

`make reproduce` part d'un clone vierge, installe l'environnement figé,
télécharge et vérifie les modèles et le corpus, régénère les PKI à graines
fixes, reconstruit l'index sémantique, évalue les deux variantes, exécute le
démonstrateur et agrège les résultats.

Validé le 1er décembre depuis un `git clone` dans un répertoire neuf.

| | Valeur |
|---|---|
| Durée | <!-- À COMPLÉTER : mesure sous `/usr/bin/time -v make reproduce`, l'ancienne valeur ne couvrant que la partie déterministe. --> |
| Machine de référence | Debian 13.7, 4 vCPU, 15,6 Go de mémoire |
| OpenSSL | 3.5.7 sur l'hôte, 3.5.9 dans le conteneur |

Les tolérances à appliquer aux mesures variables sont déclarées dans
`AUDIT.md`.

---

## 8. Licences

Code sous Apache-2.0. Documentation et données sous CC BY 4.0. Les standards du
corpus restent la propriété de leurs auteurs respectifs et ne sont pas
redistribués : ils sont téléchargés depuis leurs sources officielles.
