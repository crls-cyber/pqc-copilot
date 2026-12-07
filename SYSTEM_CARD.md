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
temps de collecte et de mise en forme. **Il ne remplace pas un audit.** Sur un
système d'information qu'il n'a jamais vu, son rappel tombe à 52,9 % — et à
36,1 % sur les seuls algorithmes (section 5) : un inventaire qu'il produit doit
être considéré comme un point de départ, jamais comme un état exhaustif.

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
| Mesures | Tailles de clés, de chiffrés d'encapsulation, de signatures et de certificats ; débit et latence de poignée de main ; temps par opération |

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
| **Principal** | `qwen3:4b` | `359d7dd4bcda` | 2,5 Go |
| Ablation, taille différente | `qwen3:8b` | `500a1f067a9f` | 5,2 Go |
| Intégration continue | `qwen3:0.6b` | `7df6b6e09427` | 522 Mo |
| Plongements (RAG) | `nomic-embed-text` | `0a109f422b47` | 274 Mo |

Tous servis localement par Ollama, en mode processeur, sans GPU ni abonnement.
Paramètres figés dans `config/experiment.yaml` : température 0, graine 42,
contexte 8 192 jetons, 2 048 jetons de génération au plus.

**Pourquoi le plus petit des deux est le modèle principal.** `qwen3:8b` tenait
ce rôle jusqu'au 6 décembre et échouait à produire un plan exploitable. Le
diagnostic a montré que l'échec venait de la spécification — champs facultatifs
dans le schéma, synthèse non bornée, nombre de vagues non exigé par le prompt —
et non du modèle : après correction, `qwen3:8b` ne défaille plus. Le choix de
`qwen3:4b` repose donc sur la mesure et non sur un contournement : meilleure
note de plan, meilleure profondeur de sourcing, meilleure couverture des actifs
urgents, et seul des deux à donner trois répétitions identiques (section 4).
`qwen3:8b` reste deux fois plus rapide ; c'est son seul avantage.

### Données

**Systèmes d'information fictifs, construits pour le projet.** La variante A
(facturation) porte 54 actifs dont 14 cachés ; la variante B (paie) en porte 70
dont 15 cachés, répartis sur six mécanismes de masquage. Chacune est accompagnée
d'une vérité terrain exhaustive.

**Corpus de standards** — six documents, téléchargés automatiquement et vérifiés
par empreinte : FIPS 203, 204 et 205, NIST IR 8547, l'avis de l'ANSSI sur la
migration post-quantique (suivi du 21 décembre 2023) et la fiche technique
**ANSSI-FT-115**, « Transition post-quantique de TLS 1.3 », version 1.0 du
2 février 2026. Découpés en 688 passages indexés en dimension 768.

> Le fichier local de cette fiche technique se nomme `ANSSI-FT-11-TLS-1.3.pdf` :
> la référence y est tronquée. Le nom est conservé tel quel parce qu'il apparaît
> dans les empreintes figées du corpus, dans l'index documentaire et dans les
> traces d'agents déjà publiées, qu'un renommage invaliderait. La référence
> exacte est celle ci-dessus.

**Aucune donnée personnelle, aucun secret réel.** Les PKI et les clés sont
régénérées localement et ne sont jamais versionnées.

---

## 4. Résultats principaux

### Inventaire

| | Variante A (développement) | Variante B (non vue) |
|---|---|---|
| Actifs plantés | 54, dont 14 cachés | 70, dont 15 cachés |
| Trouvailles | 57 | 38 |
| Rappel | 100 % | 52,9 % |
| Rappel sur actifs cachés | 100 % | 40,0 % |
| Précision | 94,7 % | 97,4 % |
| CBOM validé au schéma 1.6 | oui | oui |

**Le détail par type d'actif dit bien davantage que le taux global**, et c'est
le résultat le plus instructif de l'évaluation.

| Type d'actif | Rappel A | Rappel B | Précision B |
|---|---|---|---|
| Certificats | 100 % (10/10) | **100 %** (7/7) | 100 % |
| Matériel associé | 100 % (11/11) | 68,8 % (11/16) | 91,7 % |
| Protocoles | 100 % (7/7) | 54,5 % (6/11) | 100 % |
| Algorithmes | 100 % (26/26) | **36,1 %** (13/36) | 100 % |

L'inventaire **généralise parfaitement là où il décode une structure, et
s'effondre là où il reconnaît un vocabulaire**. Un certificat X.509 a la même
forme dans tout système d'information : le rappel reste entier sur une variante
jamais vue. Un algorithme, lui, est repéré par son nom dans du code ou une
configuration, et la variante B en emploie que le catalogue ignore.

Le pendant est tout aussi net : la précision reste à **100 % sur les algorithmes
et les protocoles** de la variante non vue. L'outil n'invente pas, il ignore.
Pour préparer une migration, c'est le bon sens de l'erreur — à condition de
connaître sa couverture, ce que cette carte existe précisément pour dire.

### Coût du post-quantique

| Grandeur | Classique | Post-quantique | Rapport |
|---|---|---|---|
| Signature | ECDSA P-256 : 71 o | ML-DSA-65 : 3 309 o | ×46,6 |
| Clé d'échange | X25519 : 44 o | ML-KEM-768 : 1 206 o | ×27,4 |
| Chiffré d'encapsulation | X25519 : 44 o (clé éphémère) | ML-KEM-768 : **1 088 o** | ×24,7 |
| Certificat | ECDSA : 396 o | ML-DSA-65 : 5 520 o | ×13,9 |
| Message `Certificate` | — | chaîne à trois niveaux : 11 144 o | ×2,0 |
| Débit de poignée de main | 2 312 /s | 1 828 /s | **−20,8 % ± 3,4** |
| Latence de poignée de main | 0,433 ms | 0,547 ms | ×1,26 |

Le surcoût en taille est d'un ordre de grandeur ; le surcoût en temps reste
modéré, et il provient surtout de la **signature**, non de l'échange de clés —
passer de X25519 à l'hybride coûte 10,6 % de débit à signature constante, quand
passer d'ECDSA à ML-DSA en coûte 15,9 % à groupe constant. Les 1 088 octets du
chiffré ML-KEM-768 sont exactement la valeur fixée par FIPS 203 : la mesure
retrouve la norme. La latence est **dérivée** du débit, `s_time` enchaînant les
connexions séquentiellement ; elle n'est pas une mesure indépendante. Toutes les
grandeurs variables sont répétées trois fois, sur des fenêtres de vingt secondes,
et publiées avec leur écart type.

### Étude d'ablation

Quatre configurations, trois répétitions chacune, une grille unique de sept
critères. Douze exécutions, **aucun échec**.

| Configuration | Score du plan | Durée moyenne |
|---|---|---|
| (b) `qwen3:4b` | **98,1 %** | 1 378,9 s |
| (c) `qwen3:8b` | **96,3 %** | 626,6 s |
| (d) `qwen3:0.6b` | 72,6 % | 117,5 s |
| (a) aucun modèle | 71,4 % | 0,87 s |

**L'apport mesuré des agents est de 26,7 points**, et il porte entièrement sur le
**sourcing**. La référence déterministe remplit parfaitement les cinq critères
qu'une règle fixe peut satisfaire — trois vagues, priorités ordonnées, effort
estimé, dépendances, couverture des actifs urgents — et obtient **zéro sur les
deux critères de citation**, une règle ne sachant pas trouver un passage de
standard. Les trois configurations avec modèle les gagnent toutes les deux.

Trois nuances, qu'il serait malhonnête de taire.

**L'apport est celui du couple RAG–modèle, pas du modèle.** `qwen3:0.6b` gagne
lui aussi les deux critères de sourcing : six cents millions de paramètres
suffisent à reporter sans la déformer une référence que la recherche
documentaire a trouvée. Ce que les modèles plus grands ajoutent, c'est de
**nommer les actifs** et d'**enchaîner les vagues**, où le plus petit s'effondre
à 0,08 et 0,00.

**La couverture des actifs est le point faible des modèles** — 0,87 pour le
meilleur contre 1,00 pour la référence. Mais la comparaison les désavantage par
construction : l'heuristique répartit *tous* les actifs sans en choisir aucun,
là où le modèle sélectionne.

**La taille ne prédit pas la qualité.** `qwen3:4b` devance `qwen3:8b` de
1,8 point en mettant deux fois plus de temps : il produit environ dix-sept mille
caractères de commentaire par audit, contre huit cent cinquante pour le second.

Enfin, trois configurations sur quatre donnent un écart-type **nul** sur leurs
trois répétitions ; seule `qwen3:8b` varie légèrement. Température nulle et
graine fixe ne garantissent donc pas l'identité stricte des répétitions, même
sur une seule machine. Les durées, elles, varient dans toutes les configurations
avec modèle.

Les résultats bruts, les traces et l'agrégat sont publiés dans
`results/ablation/`, `traces/ablation/` et `results/raw/ablation.json`. La
configuration (a) n'écrit pas de fichier par répétition : elle ne passe par
aucun sous-processus et se rejoue en moins d'une seconde.

---

## 5. Limites connues

**L'inventaire généralise mal.** Sur un système d'information non vu pendant le
développement, le rappel tombe de 100 % à 52,9 %, tandis que la précision se
maintient à 97,4 %. Autrement dit : ce que l'outil reconnaît, il le qualifie
correctement ; ce qu'il ne connaît pas, il l'ignore **en silence**. C'est le
comportement le plus dangereux des deux, car il produit un CBOM d'apparence
propre sur un périmètre amputé.

Les **trente-trois actifs manqués** se ventilent ainsi. Ces décomptes sont
calculés à partir de `results/raw/si_payroll_B.json` et non recopiés à la main :
la commande qui les produit est donnée dans `AUDIT.md`.

| Par type d'actif | | Par famille de ressource | |
|---|---|---|---|
| Algorithmes | 23 | Code applicatif (Python) | 13 |
| Matériel associé | 5 | Configuration TLS (nginx) | 6 |
| Protocoles | 5 | Configuration SSH | 4 |
| | | Sauvegardes | 4 |
| | | Configuration héritée | 3 |
| | | Dépendances déclarées | 2 |
| | | Certificats et clés | 1 |

Deux enseignements, et le second n'est pas celui qu'on attendrait.

**Ce n'est pas un problème de dissimulation.** Vingt-quatre des trente-trois
actifs manqués étaient déclarés **visibles** ; neuf seulement étaient masqués,
répartis entre fichier d'exemple d'environnement, configuration indirecte,
dépendance déclarée, clé en dur, code mort et sauvegarde. L'outil ne bute pas
sur les pièges : il bute sur l'ordinaire.

**C'est un problème de dictionnaire.** Vingt-trois des trente-trois manques sont
des algorithmes, et treize vivent dans du code applicatif. La cause de fond est
que l'analyseur **énumère des motifs appris** — il ne raisonne pas sur la
cryptographie. Élargir le catalogue déplacerait le seuil sans changer la nature
du problème.

**Le modèle n'est pas strictement déterministe**, même à température nulle et
graine fixe. Toute mesure qui en dépend est répétée trois fois.

**Les temps par opération sont dispersés** — jusqu'à 15 % d'écart-type relatif
sur `SLH-DSA-192f.verify` (4 760 ± 733 µs), le banc effectuant trop peu
d'itérations sur l'opération la plus rapide des trois. Ils sont publiés avec leur
écart type et ne figurent pas parmi les résultats principaux.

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

Validé le 7 décembre 2026 depuis un `git clone` dans un répertoire neuf.

| | Valeur |
|---|---|
| Durée de `make reproduce` | 33 min 36 s, dont 25 min 41 s pour le seul audit du copilote |
| Mémoire de pointe | 173 Mio pour le pipeline — **hors serveur de modèles**, qui est un service distinct et dont l'empreinte dépend du modèle chargé (2,5 Go pour `qwen3:4b`) |
| Machine de référence | Debian 13.7, noyau 6.12.117, 4 vCPU, 15,6 Go de mémoire |
| OpenSSL | 3.5.7 sur l'hôte, 3.5.9 dans le conteneur |
| Alimentation | **secteur** — voir l'avertissement ci-dessous |

> **Les temps dépendent de l'état d'alimentation de la machine hôte.** Mesuré le
> 7 décembre : le même banc exécuté sur batterie puis sur secteur donne un
> rapport de **×1,55 sur l'hôte et ×1,70 dans le conteneur** (débit SHA-256 sur
> blocs de 16 Kio). Les tailles, elles, ne bougent pas.
>
> Un détail méthodologique mérite d'être signalé à quiconque reproduit ce
> travail en machine virtuelle : `/proc/cpuinfo` annonce **la même fréquence
> dans les deux états**. L'invité ne voit pas le bridage de son hôte, et aucune
> introspection ne le révèle — seule une mesure le met en évidence.

Les tolérances à appliquer aux mesures variables sont déclarées dans
`AUDIT.md`.

---

## 8. Licences

Code sous Apache-2.0. Documentation et données sous CC BY 4.0. Les standards du
corpus restent la propriété de leurs auteurs respectifs et ne sont pas
redistribués : ils sont téléchargés depuis leurs sources officielles.
