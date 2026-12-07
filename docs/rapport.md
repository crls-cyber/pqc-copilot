# Copilote multi-agents de migration post-quantique : inventaire cryptographique (CBOM), analyse de risque et démonstrateur TLS hybride

**Carlos FERREIRA** — Sup de Vinci — ORCID [0009-0008-7258-7185](https://orcid.org/0009-0008-7258-7185)

Projet individuel n° 7 « Quantum-Ready », *Cryptographie appliquée et IA agentique*, édition 2026.
Version v1.0.0 — dépôt `github.com/crls-cyber/…` — DOI Zenodo : *à compléter*.

Code sous licence Apache-2.0 ; documentation et données sous CC BY 4.0.

---

## Résumé

Ce travail présente `pqc-copilot`, un copilote multi-agents qui inventorie la
cryptographie d'un système d'information, en produit un CBOM CycloneDX 1.6,
hiérarchise les actifs selon l'inégalité de Mosca et propose une feuille de route
de migration post-quantique en trois vagues, appuyée sur les standards FIPS 203,
204 et 205 indexés localement. Un démonstrateur mesure le coût réel de la
bascule : TLS 1.3 avec échange hybride `X25519MLKEM768` et certificats ML-DSA-65
sous OpenSSL 3.5.9.

Sur le système de référence, l'inventaire atteint un rappel de 100,0 % et une
précision de 94,7 %, en retrouvant les quatorze actifs délibérément dissimulés.
Sur une variante non vue pendant le développement, le rappel tombe à 52,9 % pour
une précision de 97,4 % : l'outil se tait plutôt que d'inventer. La ventilation
par type d'actif éclaire ce contraste mieux que le taux global — le rappel reste
à 100 % sur les certificats, qu'une structure permet de décoder, et chute à
36,1 % sur les algorithmes, que seul un nom permet de reconnaître. L'inventaire
généralise là où il analyse, et échoue là où il se souvient.

Le coût de la migration est mesuré plutôt qu'estimé. Une signature ML-DSA-65
pèse 46,6 fois une signature ECDSA P-256, une clé publique ML-KEM-768 27,4 fois
une clé X25519, son chiffré d'encapsulation 1 088 octets, et un empilement
entièrement post-quantique — certificats ML-DSA-65 et échange hybride — coûte
20,8 % de débit de poignée de main par rapport à la configuration classique.
SLH-DSA-192s signe 119,1 fois plus lentement que ML-DSA-65, ce qui le réserve à
des usages rares.

L'étude d'ablation compare quatre configurations sur douze exécutions sans
échec. L'apport des agents sur la qualité du plan est de **26,7 points**, et il
porte entièrement sur la capacité à citer un standard — une heuristique
déterministe remporte tous les autres critères. Trois campagnes successives ont
donné trois classements différents, chaque renversement s'expliquant par un
défaut de notre propre spécification, jamais par une variation du modèle.

**Mots-clés** — cryptographie post-quantique, CBOM, CycloneDX, agilité
cryptographique, systèmes multi-agents, LangGraph, MCP, science ouverte.

## Abstract

This work presents `pqc-copilot`, a multi-agent copilot that inventories the
cryptography of an information system, emits a CycloneDX 1.6 CBOM, ranks assets
using Mosca's inequality and proposes a three-wave post-quantum migration
roadmap grounded in locally indexed copies of FIPS 203, 204 and 205. A
demonstrator measures the real cost of the move: TLS 1.3 with the hybrid
`X25519MLKEM768` key exchange and ML-DSA-65 certificates under OpenSSL 3.5.9.

On the reference system the inventory reaches 100.0 % recall at 94.7 %
precision, finding all fourteen deliberately concealed assets. On a variant
never seen during development, recall falls to 52.9 % at 97.4 % precision: the
tool stays silent rather than inventing. Breaking those rates down by asset type
is more revealing than the global figure — recall holds at 100 % for
certificates, which a parser decodes structurally, and collapses to 36.1 % for
algorithms, which are recognised only by name. The inventory generalises where
it analyses and fails where it remembers.

Migration cost is measured rather than estimated. An ML-DSA-65 signature is 46.6
times an ECDSA P-256 one, an ML-KEM-768 public key 27.4 times an X25519 key, its
encapsulation ciphertext is 1088 bytes, and a fully post-quantum stack — ML-DSA-65
certificates plus hybrid key exchange — costs 20.8 % of handshake throughput
against the classical configuration. SLH-DSA-192s signs 119.1 times slower than
ML-DSA-65, which confines it to infrequent use.

An ablation study compares four configurations over twelve runs without failure.
The agents' contribution to plan quality is **26.7 points**, and it rests
entirely on the ability to cite a standard: a deterministic heuristic wins every
other criterion. Three successive campaigns produced three different rankings,
each reversal traceable to a defect in our own specification rather than to any
variability of the model.

**Keywords** — post-quantum cryptography, CBOM, CycloneDX, cryptographic
agility, multi-agent systems, LangGraph, MCP, open science.

---

## 1. Contexte : pourquoi migrer, et pourquoi maintenant

### 1.1 La menace

Un calculateur quantique de taille suffisante résoudrait la factorisation et le
logarithme discret en temps polynomial. RSA, Diffie-Hellman et l'ensemble des
courbes elliptiques en dépendent : leur sécurité s'effondrerait. Les primitives
symétriques et les fonctions de hachage sont nettement moins exposées.

Aucun calculateur de cette taille n'existe aujourd'hui, et ce n'est pas le
point. La menace est déjà active sous une autre forme : *harvest now, decrypt
later* — récolter maintenant, déchiffrer plus tard. Un adversaire qui capture
aujourd'hui un flux chiffré n'a qu'à le conserver. Toute donnée dont la
confidentialité doit survivre dix ou quinze ans est donc déjà en danger, quelle
que soit la date d'arrivée de la machine.

### 1.2 L'inégalité de Mosca

Michele Mosca a formulé le critère de décision sous une forme qui tient en trois
grandeurs : *x* la durée pendant laquelle la donnée doit rester secrète, *y* le
temps nécessaire pour migrer le système, *z* le temps restant avant qu'un
calculateur quantique pertinent n'existe. Dès que **x + y > z**, il est déjà
trop tard pour commencer sereinement.

Cette inégalité est le cœur de la hiérarchisation du copilote : elle transforme
une inquiétude diffuse en un ordre de priorité calculable, actif par actif. Son
application est détaillée au §2.3.

### 1.3 Les standards

Le NIST a publié le **13 août 2024** trois standards fédéraux qui fixent le
socle de la transition :

- **FIPS 203** [1] — ML-KEM, mécanisme d'encapsulation de clé, issu de CRYSTALS-Kyber ;
- **FIPS 204** [2] — ML-DSA, signature sur réseaux euclidiens, issue de CRYSTALS-Dilithium ;
- **FIPS 205** [3] — SLH-DSA, signature fondée uniquement sur des fonctions de hachage, issue de SPHINCS+.

Le NIST IR 8547 [4] décrit le calendrier de transition vers ces standards, et
l'ANSSI a précisé sa position dans un avis de suivi [5] puis une fiche technique
consacrée à TLS 1.3 [6].

Deux familles de signature coexistent délibérément : ML-DSA pour l'usage courant,
SLH-DSA comme filet de sécurité reposant sur des hypothèses différentes, au prix
de signatures beaucoup plus lourdes et plus lentes — le §2.4 chiffre ce prix.

La recommandation d'**hybridation** — combiner une primitive classique et une
primitive post-quantique de sorte que la sécurité tienne tant que l'une des deux
résiste — structure la période de transition. C'est elle qui justifie le choix de
`X25519MLKEM768` pour le démonstrateur plutôt qu'un ML-KEM seul.

Les deux affirmations normatives de cette section sont référencées à la page,
comme la grille d'ablation l'exige des agents. Le **calendrier de dépréciation**
figure au tableau de la **page 22** de [4], qui déclare les schémas à clé
publique de 112 bits « deprecated after 2030, disallowed after 2035 ». La
**recommandation d'hybridation** occupe le §1.1, **page 2**, de [5], qui la
présente comme nécessaire pendant toute la période de transition.

### 1.4 Ce que le projet apporte

Un inventaire cryptographique manuel est irréalisable à l'échelle d'un système
d'information réel : la cryptographie se cache dans le code, les fichiers de
configuration, les dépendances, les certificats, les sauvegardes et les
variables d'environnement. Le projet répond par trois contributions.

**Un inventaire outillé et mesuré.** Des outils déterministes balaient le système
et produisent un CBOM conforme à CycloneDX 1.6, validé contre le schéma. La
qualité de cet inventaire est mesurée contre une vérité terrain, sur le système
de développement *et* sur une variante jamais vue.

**Une hiérarchisation justifiée.** Chaque actif reçoit une priorité P0 à P3
issue de l'inégalité de Mosca, et la feuille de route qui en découle cite les
passages de standards sur lesquels elle s'appuie.

**Un coût mesuré, non estimé.** Le démonstrateur établit une véritable session
TLS 1.3 hybride et un canal SSH post-quantique, et en mesure les tailles et les
débits. Les surcoûts annoncés au §2.4 sont des mesures reproductibles, pas des
ordres de grandeur recopiés.

---

## 2. Justesse cryptographique

### 2.1 Les deux systèmes d'information

Deux systèmes fictifs servent de terrain. Le premier, `si_billing_A`, a servi au
développement : une application de facturation avec son API, sa configuration
nginx, sa PKI, ses sauvegardes et ses dépendances. Le second, `si_payroll_B`,
est une **variante non vue** — construite après le gel des outils, avec une
arborescence, des technologies et des procédés de dissimulation différents. Il
n'a jamais servi à régler quoi que ce soit.

Chacun porte une vérité terrain exhaustive, et une part d'actifs délibérément
**dissimulés** : clés en dur, code mort, fichiers `.env.example`, dépendances
déclarées sans appel visible, configurations incluses indirectement, sauvegardes
oubliées. Ces actifs cachés sont comptés séparément, car ce sont eux qui
distinguent un inventaire utile d'un simple `grep`.

| | `si_billing_A` | `si_payroll_B` |
|---|---|---|
| Actifs de vérité terrain | 54 | 70 |
| dont dissimulés | 14 | 15 |
| Trouvailles de l'inventaire | 57 | 38 |

### 2.2 Résultats de l'inventaire

| Mesure | `si_billing_A` | `si_payroll_B` |
|---|---|---|
| Rappel global | **100,0 %** | **52,9 %** |
| Rappel sur les actifs dissimulés | **100,0 %** | **40,0 %** |
| Précision | **94,7 %** | **97,4 %** |
| Composants au CBOM | 57 | 38 |
| CBOM valide au schéma CycloneDX 1.6 | oui | oui |

Sur le système de référence, l'inventaire ne manque **aucun** actif, dissimulés
compris, et se trompe trois fois sur cinquante-sept. Les trois faux positifs sont
instructifs : un protocole OpenPGP déduit d'un script de sauvegarde
(`backups/backup.sh`), une suite `AES256-GCM-SHA384` relevée dans un hôte
virtuel nginx désactivé (`nginx/conf.d/legacy-vhost.conf`), et une clé signalée
comme réutilisée à tort (`pki/client-mtls.key`). Aucun n'est une hallucination :
chacun provient d'une règle déterministe trop large.

Sur la variante non vue, la précision reste excellente — un seul faux positif,
de même nature que le précédent — mais le rappel s'effondre à moins d'un actif
sur deux, et à deux sur cinq pour les actifs dissimulés. Trente-trois actifs
sont manqués. Le §6 analyse cette chute, qui est le résultat le plus riche
d'enseignement du projet ; on note ici seulement sa forme : l'outil **se tait
plutôt que d'inventer**. C'est la défaillance la moins dangereuse des deux, mais
c'en est une.

### 2.3 Du CBOM à la priorité : l'application de Mosca

Le CBOM n'est pas une fin. Chaque composant inventorié reçoit trois qualifications
calculées par une règle déterministe et auditable.

**L'exposition au quantique.** *Cassé par Shor* pour l'asymétrique — y compris
l'échange de clé TLS ou SSH, car un échange capté aujourd'hui sera déchiffré
plus tard ; *affaibli par Grover* pour le symétrique court ; *résistant* ;
*sans objet* pour ce qui n'est pas un algorithme à migrer, comme une dépendance
déclarée.

**Le statut classique.** *À bannir*, *déprécié proche* ou *robuste*, déduit de
la primitive et des propriétés du certificat : expiration, signature SHA-1,
exposant public trop petit, taille de clé.

**La crypto-agilité.** *Agile* lorsque l'algorithme se change en configuration,
*modéré* lorsqu'il passe par une bibliothèque appelée dans le code, *rigide*
lorsqu'il est figé dans le code ou dans une clé.

#### Les paramètres de l'inégalité

Quatre valeurs, déclarées dans le code et modifiables sans le toucher :

| Paramètre | Valeur | Justification |
|---|---|---|
| *x* — durée de confidentialité | **10 ans** | rétention légale des factures du système modélisé |
| *y* — durée de migration | **3 ans** | ordre de grandeur d'une migration d'entreprise |
| année de référence | **2026** | figée pour la reproductibilité |
| horizons de la menace | **2030** (prudent) et **2035** (central) | jalons des feuilles de route publiques |

Un actif est déclaré exposé lorsqu'il est cassé par Shor **et** que *x + y > z*,
*z* étant le nombre d'années restant avant l'horizon considéré.

#### Un résultat que l'arithmétique rend inévitable

Avec ces valeurs, *x + y* vaut 13 ans, tandis que *z* vaut 4 ans à l'horizon
prudent et 9 ans à l'horizon central. L'inégalité est donc satisfaite dans les
deux cas, **pour tout actif cassé par Shor**.

Il faut en tirer la conséquence honnêtement : sur ce système, **l'inégalité de
Mosca ne hiérarchise pas** les actifs asymétriques entre eux — elle établit
qu'ils sont *tous* exposés, aux deux horizons. Ce qui départage ensuite P0 de P1,
c'est le **statut classique** : un actif déjà cassé par la cryptanalyse
classique passe devant un actif qui n'est menacé que par le quantique.

C'est le résultat attendu pour un système à longue rétention, et c'est le
message du scénario : lorsque la durée de confidentialité dépasse l'horizon, la
question n'est plus de savoir *si* migrer mais seulement dans quel ordre. Sur un
système à rétention courte — quelques mois —, l'inégalité trancherait au
contraire, et certains actifs sortiraient du périmètre.

#### La règle de priorité

```
statut « à bannir »                                      → P0  (immédiat)
cassé par Shor et exposé à au moins un horizon           → P1  (migration PQC)
affaibli par Grover, ou statut « déprécié proche »       → P2  (modernisation)
sinon                                                     → P3  (surveillance)
```

#### Répartition sur le système de référence

Sur les 57 actifs de la variante A : **15 en P0**, 23 en P1, 2 en P2 et 17 en P3.
Côté exposition : 28 actifs cassés par Shor, 15 résistants, 2 affaiblis par
Grover et 12 sans objet.

Les vingt-huit actifs cassés par Shor sont exposés aux deux horizons, ce qui est
le message pédagogique central du scénario.

Sur la variante B : 38 actifs, dont **8 en P0**, 18 en P1, 1 en P2 et 11 en P3 ;
19 actifs cassés par Shor, exposés aux deux horizons également.

#### Crypto-agilité

| | Agile | Modéré | Rigide | Taux d'agilité |
|---|---|---|---|---|
| Variante A | 17 | 34 | 6 | **29,8 %** |
| Variante B | 14 | 20 | 4 | **36,8 %** |

Moins d'un tiers des actifs de la variante A se remplacent par un simple
changement de configuration. Les deux tiers restants demandent de toucher au
code ou à une clé — et ce sont ces deux tiers-là qui font la durée *y* de
l'inégalité de Mosca. L'indicateur n'est donc pas décoratif : c'est lui qui
explique pourquoi une migration se compte en années et non en semaines.

### 2.4 Le coût mesuré de la migration

Toutes les valeurs de cette section proviennent de `results/metrics.json`, clé
`resultats.bench_pqc.agrege`, mesurées le 7 décembre 2026 sous **OpenSSL
3.5.9**, en trois répétitions de vingt secondes par configuration. Les intervalles donnés sont des écarts-types sur trois mesures ; les
valeurs sans intervalle sont déterministes.

#### Tailles, en octets

| | ML-DSA-65 | SLH-DSA-192f | SLH-DSA-192s | ECDSA P-256 | RSA-2048 |
|---|---|---|---|---|---|
| Signature | 3 309 | 35 664 | 16 224 | 71,0 ± 1,0 | 256 |
| Clé publique | 1 974 | 66 | 66 | 91 | 294 |
| Certificat | 5 520 | 35 967 | 16 527 | 396 | 791 |

Pour l'échange de clé : **ML-KEM-768** expose une clé publique de 1 206 octets
contre 44 pour **X25519**, soit un facteur 27,4, et un chiffré d'encapsulation
de **1 088 octets** — exactement la taille que fixe FIPS 203, ce qui vaut
contrôle de la chaîne de mesure. X25519 n'a pas de chiffré : l'échange
Diffie-Hellman renvoie une clé publique éphémère, de 44 octets, qui joue le
même rôle dans la poignée de main ; le rapport est donc de 24,7.

Deux lectures méritent attention. SLH-DSA affiche les plus petites clés publiques
du tableau — 66 octets — et de très loin les plus grosses signatures. Et le
rapport entre les deux variantes de SLH-DSA s'inverse selon le critère : la
variante *fast* produit une signature 2,2 fois plus grosse que la variante
*small*, mais signe bien plus vite.

#### Temps d'opération, en microsecondes

| | keygen | sign | verify |
|---|---|---|---|
| ML-DSA-65 | 4 247 ± 380 | **4 505 ± 332** | 3 999 ± 319 |
| SLH-DSA-192f | 4 738 ± 406 | **26 170 ± 1 410** | 4 760 ± 733 |
| SLH-DSA-192s | 52 232 ± 1 541 | **533 740 ± 28 104** | 3 821 ± 157 |

La vérification coûte à peu près la même chose partout, entre 3,8 et 4,7 ms. La
signature, elle, s'étale sur deux ordres de grandeur : **×5,8 ± 0,3** pour
SLH-DSA-192f et **×119,1 ± 13,5** pour SLH-DSA-192s, relativement à ML-DSA-65.
Une demi-seconde par signature exclut SLH-DSA-192s de tout usage en ligne ; il
reste pertinent là où l'on signe rarement et où l'on souhaite ne pas dépendre
des hypothèses de sécurité des réseaux euclidiens — racines d'autorité,
signature de micrologiciel.

#### Chaîne de certificats

Une chaîne complète en ML-DSA-65 pèse 5 540 octets pour la racine, 5 551 pour
l'intermédiaire et 5 593 pour la feuille, soit **11 144 octets** transmis
pendant la poignée de main. Servir la chaîne plutôt qu'un certificat unique
multiplie par **2,0** le volume de certificats échangés.

#### Débit de poignée de main, en connexions par seconde

| Signature | Échange de clé | Débit | Latence (ms) |
|---|---|---|---|
| RSA-2048 | X25519 | 2 579,3 ± 47,7 | 0,388 |
| ECDSA P-256 | X25519 | 2 312,0 ± 92,6 | 0,433 |
| ECDSA P-256 | X25519MLKEM768 | 2 066,2 ± 76,4 | 0,484 |
| ML-DSA-65 | X25519 | 1 944,2 ± 43,2 | 0,515 |
| ML-DSA-65 | X25519MLKEM768 | **1 828,3 ± 22,0** | **0,547** |

La configuration entièrement post-quantique coûte **−20,8 % ± 3,4** de débit par
rapport à la référence classique `ECDSA P-256 + X25519`. Le coût se décompose :
à signature constante, l'échange hybride seul retire **10,6 %** ; à groupe
constant, le certificat ML-DSA-65 seul en retire **15,9 %**. C'est donc la
**signature**, non l'encapsulation de clé, qui pèse le plus lourd.

La latence de la dernière colonne est **dérivée** du débit et non mesurée
séparément : `s_time` enchaîne les connexions l'une après l'autre, donc mille
divisé par le débit donne le temps moyen d'une poignée de main. Elle figure ici
parce que le sujet demande latence *et* débit, et elle est signalée comme
dérivée pour qu'on ne la prenne pas pour une mesure indépendante.

On note au passage que `RSA-2048 + X25519` devance `ECDSA P-256 + X25519` : la
vérification RSA est très bon marché côté client, et c'est elle que mesure le
débit de poignée de main. Un tel détail rappelle qu'une mesure de débit dépend
autant du côté mesuré que de l'algorithme.

**Conclusion opérationnelle.** Perdre un quart du débit de poignée de main n'est
pas rédhibitoire : le coût porte sur l'établissement de session, non sur le
transfert. Il se compense par la reprise de session, le maintien des connexions,
ou simplement par du matériel. L'obstacle réel de la migration n'est pas la
vitesse, c'est l'inventaire — savoir *où* se trouve la cryptographie à changer.
C'est précisément ce que le §2.2 mesure, et où le travail est le moins bon.

### 2.5 Le démonstrateur

Les chiffres du §2.4 ne viennent pas d'une bibliothèque appelée à vide : ils
viennent d'une infrastructure réellement montée, dans un conteneur dédié
embarquant **OpenSSL 3.5.9**, séparé de l'environnement du projet.

**Une PKI post-quantique à trois niveaux.** Une racine ML-DSA-65 auto-signée
avec `CA:TRUE` et `keyCertSign`, une autorité intermédiaire contrainte par
`pathlen:0`, et un certificat de serveur `CA:FALSE` portant `serverAuth` et son
nom alternatif. La chaîne n'est pas supposée valide : elle est **vérifiée** par
`openssl verify` contre la racine, l'intermédiaire fourni comme non approuvé.
C'est cette chaîne qui pèse les 11 144 octets du §2.4.

**Une session TLS 1.3 hybride.** Le banc établit de vraies connexions entre un
serveur et un client OpenSSL en forçant le groupe `X25519MLKEM768`, et mesure le
débit de poignée de main. Les cinq combinaisons de signature et d'échange du
tableau du §2.4 sont obtenues ainsi, chacune répétée trois fois.

**Les trois familles de signature** — ML-DSA-65, SLH-DSA-192f et SLH-DSA-192s —
sont mesurées sur leur cycle complet : génération de clé, signature,
vérification, et tailles des clés publiques, des signatures et des certificats.

**Un canal SSH post-quantique.** La démonstration relève d'abord les échanges de
clés hybrides que la machine propose — `sntrup761x25519-sha512`, sa variante
OpenSSH, et `mlkem768x25519-sha256` —, puis établit une connexion en **forçant**
ce dernier. La trace conservée montre la négociation des deux côtés :

```
cote client  : debug1: kex: algorithm: mlkem768x25519-sha256
cote serveur : debug1: kex: algorithm: mlkem768x25519-sha256 [preauth]
```

avec `OpenSSH_10.0p2 Debian-7+deb13u4, OpenSSL 3.5.7`.

**Une limite déclarée.** Contrairement au reste du démonstrateur, la
démonstration SSH s'exécute sur la **machine hôte** et non dans le conteneur,
car elle exige un OpenSSH récent. La cible vérifie la présence de
`mlkem768x25519-sha256` avant de s'exécuter et se contente d'un message
explicite si elle manque. C'est le seul élément du démonstrateur dont la
reproduction dépend de la machine, et il est suivi comme tel.

---

## 3. Système multi-agents, MCP et contrôle humain

### 3.1 Le principe directeur

Une phrase gouverne toute l'architecture, et elle figure en tête du serveur
d'outils : **toute la cryptographie et tous les calculs sont faits dans du code
déterministe déjà testé ; le modèle de langage ne fait que décider quel outil
appeler.**

Ce partage n'est pas un détail d'implémentation, c'est la condition de validité
du travail. Un modèle de langage qui déduirait lui-même qu'un certificat est en
RSA-2048, ou qui estimerait de tête le coût d'une poignée de main, produirait des
affirmations invérifiables. Ici, chaque chiffre du §2 sort d'un outil
déterministe couvert par des tests ; le modèle choisit l'outil, lit son résumé et
rédige. Son apport est l'orchestration et la mise en forme, pas la mesure.

### 3.2 Cinq agents, un graphe

Le graphe est un `StateGraph` LangGraph sur un état partagé typé, `EtatAudit`,
décrit en Pydantic. Cinq agents s'y enchaînent.

| Agent | Rôle | Outils | Qui décide de l'appel |
|---|---|---|---|
| **Inventoriste** | balaie le SI et produit les trouvailles | `semgrep_crypto`, `analyser_x509`, `scan_ssh`, `scan_tls_lab`, `detecter_cles_reutilisees` | **le modèle** |
| **Cartographe** | assemble et valide le CBOM | `construire_cbom`, `valider_schema` | le code |
| **Analyste** | évalue le risque quantique par actif | `score_mosca` | le code |
| **Architecte** | rédige la feuille de route en vagues | `rechercher_standard` | le code (trois requêtes fixes) |
| **Démonstrateur** | mesure le coût de la bascule et rend un verdict | `bench_pqc` | le code |

La dernière colonne est le point le plus important du tableau, et le §3.4 y
revient : un seul agent sur cinq confie au modèle le choix de l'outil.

Le flux nominal est linéaire jusqu'à l'Architecte, puis se ramifie :

```
START → Inventoriste → Cartographe → Analyste → Architecte → [validation humaine]
                                          ↑                        │
                                          └──── verdict négatif ────┤
                                                                    ↓
                                                            Démonstrateur → END
```

Deux arêtes conditionnelles portent la logique. La première décide, après la
validation, si l'audit continue vers le Démonstrateur ou s'arrête. La seconde
renvoie à l'Architecte lorsque le Démonstrateur juge le plan irréalisable, dans
la limite de `max_iterations = 2` — c'est la boucle de vérification.

Un choix de conception mérite d'être signalé : les routeurs ne renvoient que des
libellés (`"demonstrateur"`, `"architecte"`, `"fin"`). Ils sont donc testables
sans LangGraph, sans serveur MCP et sans modèle de langage, ce dont les tests
unitaires tirent parti.

### 3.3 MCP comme couche d'outils

Les dix outils sont exposés par un serveur **Model Context Protocol** bâti sur
le SDK officiel (FastMCP), sous le nom `pqc-copilot`, en transport `stdio`. Les
agents les consomment par un client MCP (`langchain-mcp-adapters`), qui les
charge indexés par nom.

MCP n'est pas ici une décoration. Il impose une frontière de processus entre le
modèle et le code qui exécute : le serveur est lancé comme un sous-processus
Python distinct, et la seule chose qui franchit la frontière est un appel
d'outil nommé, avec ses arguments typés, et un résultat JSON. Le modèle n'a
aucun accès au système de fichiers, aucun accès au réseau, et aucun moyen
d'exécuter du code arbitraire.

### 3.4 Ce que le modèle n'a pas le droit de faire

La restriction des outils prend deux formes dans le code, et la seconde est de
loin la plus forte.

**Pour l'Inventoriste : une liste fermée appliquée.** C'est le seul agent dont le
modèle choisit lui-même les appels — il doit décider quel scanner lancer sur quel
emplacement, ce qu'aucune règle fixe ne ferait aussi bien. Le dictionnaire remis
à sa boucle d'exécution est filtré par sa liste d'autorisations, et il **est**
cette liste. Si le modèle demande un outil absent — nom halluciné, ou tentative
d'atteindre l'outil d'un autre agent — la boucle refuse : l'appel est journalisé
avec le motif `hors liste fermee`, le modèle reçoit « Outil non autorisé pour cet
agent », et l'exécution continue. Rien ne s'exécute, rien ne plante, la tentative
laisse une trace datée.

**Pour les quatre autres : aucun outil n'est exposé au modèle.** Le Cartographe,
l'Analyste, l'Architecte et le Démonstrateur appellent leurs outils depuis le
code, de façon déterministe. Le modèle n'a aucune fonction liée : il reçoit un
résumé déjà calculé et produit soit une phrase de synthèse, soit une sortie
structurée validée par Pydantic. Il ne peut donc pas appeler le mauvais outil,
puisqu'il ne peut en appeler aucun.

Ce partage découle de la nature des tâches. Chercher la cryptographie dans une
arborescence inconnue demande du jugement ; valider un CBOM contre un schéma,
appliquer l'inégalité de Mosca ou lancer un banc de mesure n'en demande aucun.
Partout où une règle fixe suffit, le modèle est écarté du chemin d'exécution.

**Une faiblesse de conception, déclarée plutôt que corrigée.** Les constantes
`OUTILS` des quatre agents qui n'appellent aucun outil sont **déclaratives** :
elles documentent l'intention, mais aucune ligne de code ne les lit, à la
différence de celle de l'Inventoriste, qui est effectivement passée au modèle.
La restriction est donc réelle pour l'Inventoriste et purement documentaire pour
les quatre autres — ce qui est sans conséquence aujourd'hui, puisqu'ils n'ont pas
de boucle d'outils, mais deviendrait un défaut de sécurité le jour où l'on en
ajouterait une sans vérifier. Le point est signalé ici, et non corrigé à
quelques heures du dépôt : une modification de l'orchestration invaliderait la
campagne d'ablation qui vient d'être mesurée.

### 3.5 Économie de contexte, et pourquoi elle protège

Aucun agent ne reçoit de données brutes. La boucle de l'Inventoriste ne lui
renvoie qu'un **résumé** de chaque résultat d'outil — « `semgrep_crypto` : 57
trouvaille(s) (algorithm : 41, protocol : 11, related-crypto-material : 5) » —
tandis que les résultats complets partent au journal et dans la collecte qui
alimentera le CBOM. Les quatre autres agents reçoivent de même un condensé
construit par le code : un décompte de composants et un verdict de validation
pour le Cartographe, le résumé de l'analyse pour l'Analyste, au plus quarante
actifs prioritaires sous forme de lignes `priorité | primitive | emplacement`
pour l'Architecte, et les seuls surcoûts mesurés pour le Démonstrateur.

La motivation première est budgétaire : un contexte de 8 192 jetons ne contient
pas le contenu d'un système d'information. Mais l'effet de bord est une
propriété de sécurité. **Le modèle ne lit jamais le contenu des fichiers
audités** ; une consigne malveillante déposée dans un commentaire de code ou
dans un fichier de configuration ne lui parvient donc pas. Le §5.1 y revient.

Une exception mérite d'être nommée plutôt que passée sous silence : l'Architecte
reçoit les **extraits de standards** rapportés par le RAG, tronqués à 300
caractères, avec leur source et leur page. Ce sont les seules données textuelles
externes à entrer dans un contexte de modèle. Elles proviennent d'un corpus de
six documents fixé et dont les empreintes sont publiées, et non du système
audité.

### 3.6 Bornes et dégradation

Tout appel externe est borné. Un appel au modèle ne peut dépasser **1 800 s**,
un appel d'outil **180 s**, et une exécution complète du copilote, dans le cadre
de l'étude d'ablation, **5 400 s**. Chaque agent est en outre limité à **six
tours** de boucle d'outils.

Les deux premières bornes sont des mesures, pas des valeurs choisies au hasard :
le 6 décembre 2026, avec le mode raisonnement actif, l'appel de l'Architecte
dépassait 1 200 s et celui du Démonstrateur y aboutissait tout juste. Deux agents
sur cinq étaient collés au plafond. La borne a été relevée à 1 800 s, mais le
correctif réel est en amont — la désactivation du bloc de raisonnement, inutile
pour une sortie structurée validée par Pydantic.

La dégradation est gracieuse. Un outil en échec ou en dépassement n'interrompt
pas l'agent : l'erreur est journalisée, le modèle en est informé par un message
d'outil, et la boucle continue. Un dépassement sur le modèle lui-même remonte en
revanche jusqu'à l'agent, qui produit alors un repli — et c'est exactement le
mécanisme que l'on observe sur la configuration (c) au §5.2.

### 3.7 Contrôle humain

Un point de validation est inséré **entre l'Architecte et le Démonstrateur**,
c'est-à-dire avant toute action coûteuse. En ligne de commande, il interroge
l'opérateur ; dans `make reproduce`, il s'exécute automatiquement.

Ce mode automatique n'est pas un approbateur aveugle. Il refuse un plan sans
vague — le repli que l'Architecte produit lorsque sa génération échoue. Et le
routeur applique de toute façon la même règle, quel que soit le rappel fourni
par l'appelant : un plan inexploitable arrête l'audit même si la validation a
été accordée. La garantie ne dépend donc pas de la bonne foi du code appelant.

Ce double verrou vient d'une mesure. Le 6 décembre 2026, l'approbation
inconditionnelle a estampillé un plan à zéro vague, après quoi le Démonstrateur
a consommé vingt minutes de génération pour juger « réalisable » un artefact qui
n'existait pas.

### 3.8 Journal

Chaque message d'agent et chaque appel d'outil — arguments, résultat complet ou
erreur — est écrit dans un journal JSONL, une ligne par événement, horodatée en
UTC. C'est ce journal qui rend l'audit **rejouable** : on peut reconstituer quel
agent a demandé quel outil, avec quels arguments, et ce qu'il a obtenu en
retour. Les traces de la campagne d'ablation en sont l'illustration directe,
puisqu'elles ont servi à diagnostiquer les défauts rapportés au §8.

---

## 4. Exigences complémentaires et seuils minimaux

Le sujet énumère six exigences qu'il déclare « partie intégrante du sujet et non
facultatives », puis trois seuils chiffrés. Cette section les reprend une à une.

### 4.1 Les six exigences

**1. SLH-DSA en plus de ML-DSA.** Les deux variantes — *fast* et *small* — sont
mesurées en génération, signature et vérification aux côtés de ML-DSA-65 (§2.4).
Les hypothèses de sécurité diffèrent, et c'est la raison d'être des deux
familles : ML-DSA repose sur des problèmes de réseaux euclidiens, SLH-DSA sur la
seule résistance d'une fonction de hachage, hypothèse plus ancienne et mieux
éprouvée. Si une avancée affaiblissait les réseaux, SLH-DSA resterait debout.
Son prix est mesuré : une signature 4,9 à 10,8 fois plus lourde, et jusqu'à
119,1 fois plus lente. Un filet de sécurité, pas un remplaçant.

**2. Chaîne de certificats ML-DSA et impact sur la poignée de main.** Trois
niveaux — 5 540, 5 551 et 5 593 octets — soit 11 144 octets transmis, le double
d'un certificat unique.

**3. Indicateur de crypto-agilité par actif.** Agile lorsque l'algorithme se
négocie en configuration, modéré lorsqu'il passe par une bibliothèque appelée
dans le code, rigide lorsqu'il est figé dans le code ou dans une clé. Taux
global : 29,8 % sur A, 36,8 % sur B ; répartition au §2.3.

**4. Feuille de route en trois vagues, en Gantt engendré depuis les données.**
Chaque vague porte une priorité, un effort en jours-homme et des dépendances —
les trois champs qui alimentent le diagramme, et dont le §8.4 raconte pourquoi
ils étaient restés vides jusqu'au 6 décembre. Le diagramme est publié en
`results/figures/gantt-vagues.svg`, régénéré par `make site` depuis le plan du
passage de production, celui de `qwen3:4b` et non d'une configuration
d'ablation. Il montre les trois vagues à l'échelle de leur effort : cinq
jours-homme, douze, puis trois, soit vingt au total, en dépendances strictement
séquentielles.

**5. Tableau de bord HTML engendré depuis le CBOM, publié sur GitHub Pages.**
À l'adresse `crls-cyber.github.io/pqc-copilot`. Il est *engendré*, non écrit :
un script lit le CBOM et les métriques, de sorte qu'aucun chiffre affiché ne
puisse diverger de sa source.

**6. SSH : inventaire des échanges de clés et démonstration hybride.**
L'inventaire relève les algorithmes d'échange, de chiffrement et
d'authentification déclarés, les clés d'hôte et les clés autorisées. La
démonstration établit une session réelle négociant `mlkem768x25519-sha256`,
dont la trace est conservée (§2.5).

### 4.2 Les seuils minimaux

| Seuil exigé | Atteint |
|---|---|
| 40 actifs cryptographiques au moins | **54** sur la variante A, **70** sur la variante B |
| dont 10 « cachés » au moins | **14** sur A, **15** sur B |
| 2 variantes du système d'information | A pour le développement, **B jamais vue** avant son évaluation |
| 3 répétitions pour toute mesure dépendant du modèle | **3** par configuration d'ablation, **3** pour chaque mesure du banc cryptographique |
| Couverture de tests ≥ 70 % | **86 %** sur le paquet des outils déterministes, seuil verrouillé en intégration continue |

Les actifs cachés méritent un mot, car ils sont le cœur de la difficulté. Il ne
s'agit pas d'actifs rares mais d'actifs **invisibles à une recherche textuelle** :
une clé en dur, un algorithme dans du code mort, une dépendance déclarée sans
appel visible, une configuration incluse indirectement, une sauvegarde oubliée,
un fichier d'exemple de variables d'environnement. Le rappel sur ces actifs-là
est rapporté séparément au §2.2, et il est le plus sévère des deux.

### 4.3 Les contraintes du système agentique

L'annexe A du sujet impose au moins quatre agents spécialisés — chacun avec un
rôle, un prompt système versionné, une liste fermée d'outils et une sortie
structurée validée —, un orchestrateur explicite, un état partagé typé, au moins
une boucle de vérification, et une journalisation exhaustive. Elle précise qu'un
prompt unique simulant plusieurs rôles ne satisfait pas la définition.

Le §3 décrit comment chacun de ces points est réalisé : cinq agents, un graphe
avec deux arêtes conditionnelles, un état Pydantic, une boucle de vérification
bornée à deux itérations, et un journal JSONL d'une ligne par événement.

Deux exigences méthodologiques supplémentaires relèvent de cette section. La
**page de résultats publique**, engendrée automatiquement depuis `metrics.json`,
est celle du point 5 ci-dessus. L'**interface en ligne de commande documentée**
permet de rejouer une exécution unitaire et d'en afficher les traces.

Elle se résume à deux commandes. La première rejoue un audit unitaire en
choisissant le système, le modèle et la graine ; la seconde relit un journal
JSONL et en restitue le déroulé agent par agent.

```bash
uv run python scripts/run_audit.py --si data/si_payroll_B --modele qwen3:4b \
    --graine 42 --sortie resultat.json --traces journal.jsonl
uv run python scripts/run_audit.py --afficher-traces journal.jsonl
```

L'option `--brut` affiche les lignes JSON telles quelles plutôt que mises en
forme, et `--auto` accorde la validation sans opérateur, ce qu'exige
`make reproduce`.

---

## 5. Exigences méthodologiques communes

### 5.1 Modèle de menace du système multi-agents

Le copilote fait lui-même l'objet d'une analyse de menaces, détaillée dans
`docs/MODELE_DE_MENACE.md` : dix-sept menaces numérotées, réparties sur les six
catégories STRIDE, chacune avec sa contre-mesure, la façon dont celle-ci est
vérifiée, et le risque qui subsiste. Cette section en donne la structure et les
conclusions ; le document porte le détail.

**Quatre frontières de confiance** sont identifiées : du système audité vers les
outils, des outils vers le modèle, du corpus de standards vers le modèle, et du
modèle vers les outils. C'est le franchissement de ces frontières qui définit les
menaces, et non la liste des composants.

**Les trois menaces nommées par le sujet** sont traitées en premier.

*Injection de consignes* (T-01). Un fichier audité pourrait contenir un texte
destiné au modèle. La contre-mesure est structurelle : le modèle ne reçoit
jamais le contenu des fichiers, seulement des résumés calculés par le code — un
décompte par type, pas des lignes de source. Une consigne déposée dans un
commentaire n'atteint pas le contexte.

*Donnée piégée renvoyée par un outil* (T-02). Même parade, complétée par la
tolérance aux pannes : un outil qui échoue ou dépasse son délai n'interrompt pas
l'agent, l'erreur est journalisée et la boucle continue.

*Appel d'outil halluciné* (T-03). Un seul agent sur cinq peut appeler des outils,
et sa liste d'autorisations est appliquée par le code. Un nom hors liste est
refusé, journalisé avec son motif, et rien ne s'exécute.

**Deux risques sont explicitement acceptés**, plutôt que minimisés : l'appartenance
au groupe `docker`, qui équivaut à un accès administrateur implicite — démontré
empiriquement, mais imposé par l'exigence d'un `make reproduce` sans intervention
—, et l'installeur d'Ollama, qui ne vérifie pas l'empreinte du binaire
téléchargé. Le script a été inspecté intégralement avant exécution ; la confiance
repose sur HTTPS seul.

Deux des contre-mesures ont évolué pendant les travaux, et le document a été mis
à jour le 7 décembre plutôt que laissé périmé. La détection de secrets (T-09),
qui n'était encore qu'un manque identifié, est en intégration continue depuis le
6 décembre. Et les bornes d'appel (T-13) sont passées de 1 200 à 1 800 secondes,
complétées par une borne sur le nombre de jetons produits — c'est le §8.4 qui
raconte pourquoi la seconde était nécessaire.

### 5.2 Étude d'ablation

Le sujet impose trois configurations : une référence sans modèle de langage, le
système avec un modèle tenant sur 8 Go, et le système avec un second modèle de
taille différente. Nous en comparons **quatre**, la quatrième étant un modèle
très petit — le sujet n'interdit pas d'en ajouter une, et son §10 fait de la
comparaison de deux modèles locaux un prolongement crédité.

| | Modèle | Rôle dans l'étude |
|---|---|---|
| (a) | aucun | référence : outils déterministes et heuristique codée en dur |
| (b) | `qwen3:4b` | le système sur une machine de 8 Go |
| (c) | `qwen3:8b` | le second modèle, de taille différente |
| (d) | `qwen3:0.6b` | configuration supplémentaire, hors exigence |

Trois répétitions chacune, une grille unique de sept critères, les échecs
comptés à part. Le protocole est décrit au §6.1 et les résultats analysés au
§6.2 ; cette section porte les chiffres bruts.

| Configuration | Score du plan | Vagues | Durée moyenne | Retenues | Échecs |
|---|---|---|---|---|---|
| (b) `qwen3:4b` | **98,1 %** | 3,0 | 1 378,9 s | 3 | 0 |
| (c) `qwen3:8b` | **96,3 %** | 3,0 | 626,6 s | 3 | 0 |
| (d) `qwen3:0.6b` | 72,6 % | 3,0 | 117,5 s | 3 | 0 |
| (a) aucun modèle | 71,4 % | 3,0 | 0,87 s | 3 | 0 |

Douze exécutions, **aucun échec**. Le détail par critère et l'analyse figurent
au §6.2.

Une précision de méthode qui conditionne la lecture de ces chiffres. La grille
et le schéma de sortie ont été corrigés le 6 et le 7 décembre, après que la
campagne initiale eut révélé qu'ils notaient des exigences que les instructions
ne formulaient pas. **Les résultats publiés ici proviennent tous de la version
corrigée**, les quatre configurations ayant été remesurées ensemble. Les
versions antérieures ne sont pas conservées comme résultats : elles sont
rapportées au §8 comme défauts, avec ce qu'elles donnaient et pourquoi elles
étaient fausses.

### 5.3 Robustesse aux défaillances

Le sujet demande que des fautes soient injectées — outil en échec ou hors délai,
sortie JSON invalide, réponse vide — et que l'orchestrateur réessaie, se replie
ou s'arrête proprement, le tout couvert par des tests automatisés.

Trois mécanismes y répondent, et le §3.6 en donne les valeurs.

**Bornes de temps.** Tout appel externe est encadré : le modèle, l'outil, et
l'exécution complète dans le cadre de l'ablation. Un dépassement devient une
erreur lisible, jamais un blocage.

**Dégradation plutôt qu'arrêt.** Un outil en échec est journalisé, le modèle en
est informé par un message d'outil, et la boucle continue. Une génération
structurée qui échoue déclenche un repli : l'Architecte produit un plan minimal
mais valide, le Démonstrateur un verdict « non réalisable » qui **conserve les
mesures déjà prises**.

**Bornes de boucle.** Six tours d'appels d'outils par agent, deux itérations de
la boucle de vérification du plan.

Ces replis ont une conséquence que le §8.2 détaille : un repli produit un
résultat pauvre mais syntaxiquement valide, qui peut passer pour un succès si
l'on ne juge que sur le code de retour. C'est précisément l'erreur que nous
avons commise, et corrigée.

Cinq tests d'injection de fautes, réunis dans `tests/test_robustesse.py`,
couvrent ces mécanismes un à un :

| Test | Ce qu'il établit |
|---|---|
| `test_borne_leve_timeout` | un appel qui dépasse son délai devient une erreur explicite |
| `test_borne_laisse_passer_resultat` | la borne n'altère pas un appel qui aboutit |
| `test_boucle_outils_resiste_outil_en_echec` | un outil en échec n'interrompt pas l'agent |
| `test_architecte_repli_sur_echec` | une génération structurée en échec produit un plan de repli |
| `test_demonstrateur_repli_conserve_mesures` | un verdict indisponible conserve les mesures déjà prises |

Aucun ne requiert de modèle de langage : les bornes, les replis et la tolérance
aux pannes se testent sans rien générer.

### 5.4 Couverture de tests et versionnement des prompts

La couverture mesurée en intégration continue est de **86 %** sur le paquet des
outils déterministes, pour un seuil exigé de 70 % — seuil verrouillé dans la
tâche de test, qui échoue en deçà. Sur l'ensemble du paquet elle est de 71 %,
tirée vers le bas par l'indexation sémantique, qui s'éprouve par les résultats
du copilote et non par des tests unitaires.

Chaque agent dispose d'un prompt système versionné dans un fichier distinct,
chargé à l'exécution et suivi par git. `prompts/CHANGELOG.md` consigne chaque
modification notable **avec son effet mesuré**, ce que le sujet exige
explicitement. Le journal compte à ce jour quatre entrées : l'externalisation
des prompts, l'ajout du champ `standard`, celui de l'effort et des dépendances,
et la refonte décrite au §8.4.

L'entrée du 6-7 décembre de `src/pqc_copilot/prompts/CHANGELOG.md` porte
désormais l'effet mesuré de la refonte, configuration par configuration : (a)
71,4 → 71,4, (b) 42,9 → 98,1, (c) trois échecs → 96,3, (d) 57,1 → 72,6. Le fait
que la **référence déterministe n'ait pas bougé** est ce qui donne sa valeur au
tableau : si la grille avait été rendue plus clémente, elle aurait monté elle
aussi. L'entrée précédente, dont l'attente s'est révélée fausse, n'a pas été
réécrite : une note datée la corrige et renvoie à la suivante.

---

## 6. Protocole expérimental et analyse critique des résultats

### 6.1 Protocole

**Ce qui est comparé.** Quatre configurations produisent le même artefact — un
plan de migration en vagues — à partir du même système d'information, et sont
notées par la **même** grille. C'est cette symétrie qui autorise une conclusion
sur l'apport des agents : la référence sans modèle ne bénéficie d'aucune
indulgence, et elle n'en a pas besoin pour bien figurer.

**D'où viennent les critères.** Les sept critères sont tirés des mots du sujet —
feuille de route en trois vagues, priorités, effort estimé, dépendances, plan
appuyé sur les standards indexés — et non de ce que nos agents savent faire.
Cinq jugent la **forme** du plan, deux son **fond** : la couverture des actifs
prioritaires et la vérifiabilité de la référence citée. Les deux scores sont
publiés séparément, car une moyenne unique laisserait la forme compenser le fond.

**Répétitions et déterminisme.** Trois répétitions par configuration, comme
l'exige le sujet. Température nulle et graine fixe rendent les répétitions
identiques sur une même machine — ce qui se vérifie dans les résultats, où
l'écart-type est nul. Il faut en tirer la bonne conclusion : **cela ne mesure
pas la stabilité du modèle, cela vérifie le déterminisme du dispositif.** Trois
répétitions identiques n'établissent pas qu'un quatrième tirage donnerait le
même score sur une autre machine ; le §7.6 montre d'ailleurs le contraire.

**Traitement des échecs.** Une exécution qui ne produit pas de plan exploitable
est un **échec de mesure**, exclu des moyennes et compté séparément. Moyenner un
score nul avec de vraies mesures fabriquerait une conclusion fausse — nous
l'avons fait une fois, et le §8.2 raconte ce qu'elle donnait.

**Ce que le protocole ne couvre pas.** L'ablation porte sur un seul système
d'information, la variante A. Elle mesure la qualité du **plan**, non celle de
l'inventaire, qui est identique dans les quatre configurations : les 57
trouvailles sont produites par le même code déterministe. C'est voulu — seule
la partie confiée aux agents varie.

### 6.2 L'apport mesuré des agents

Douze exécutions, aucun échec, quatre configurations produisant chacune trois
vagues.

| Critère | (a) aucun | (b) `4b` | (c) `8b` | (d) `0.6b` |
|---|---|---|---|---|
| Trois vagues renseignées | 1,00 | 1,00 | 1,00 | 1,00 |
| Priorités ordonnées | 1,00 | 1,00 | 1,00 | 1,00 |
| Effort renseigné | 1,00 | 1,00 | 1,00 | 1,00 |
| Dépendances explicites | 1,00 | 1,00 | 1,00 | **0,00** |
| Standard renseigné | **0,00** | 1,00 | 1,00 | 1,00 |
| Standard vérifiable | **0,00** | 1,00 | 1,00 | 1,00 |
| Couverture des actifs P0 et P1 | 1,00 | 0,87 | 0,75 | **0,08** |

| | Score du plan | Forme | Fond | Durée (s) |
|---|---|---|---|---|
| (b) `qwen3:4b` | **98,1 ± 0,0** | 100,0 | 93,4 | 1 378,9 ± 189,8 |
| (c) `qwen3:8b` | **96,3 ± 0,2** | 100,0 | 87,3 ± 0,8 | 626,6 ± 135,3 |
| (d) `qwen3:0.6b` | 72,6 ± 0,0 | 80,0 | 53,9 | 117,5 ± 8,4 |
| (a) aucun modèle | 71,4 ± 0,0 | 80,0 | 50,0 | 0,87 ± 0,03 |

#### La conclusion

**L'apport des agents est de 26,7 points**, et il porte entièrement sur le
**sourcing**. Les deux seuls critères que la référence déterministe échoue sont
les deux critères de citation : renseigner une référence normative, et que
celle-ci désigne un document et une page qui existent. Une règle fixe ne sait
pas le faire, car cela suppose une recherche sémantique dans un corpus.

Le reste de la forme — compter trois vagues, les ordonner par priorité, chiffrer
un effort, enchaîner les dépendances — une règle le fait parfaitement, en moins
d'une seconde, là où le meilleur modèle met vingt-trois minutes.

#### Ce que les agents coûtent

La couverture des actifs prioritaires, et le tableau le montre sans
complaisance : 1,00 pour la référence, 0,87 pour le meilleur modèle.

Cette comparaison doit être lue avec une réserve honnête. La référence couvre
100 % des actifs urgents **par construction** : son heuristique les répartit
tous, sans en choisir aucun. Le modèle, lui, sélectionne — et en oublie treize
pour cent. Le critère favorise donc structurellement la règle fixe, et l'écart
réel entre « tout ranger » et « bien choisir » n'est pas mesuré ici.

#### La taille du modèle ne prédit pas la qualité

C'est le résultat le plus contre-intuitif. `qwen3:4b` **devance** `qwen3:8b` de
1,8 point, en mettant **deux fois plus de temps**. L'écart tient entièrement à
la couverture des actifs — 0,87 contre 0,75 — le plus petit des deux en nommant
davantage.

Et la durée s'explique par un comportement que l'ablation révèle à instructions
rigoureusement identiques : `qwen3:4b` produit environ **dix-sept mille
caractères** de commentaire par audit, là où `qwen3:8b` en produit huit cent
cinquante et `qwen3:0.6b` six cent cinquante. Il génère deux fois et demie plus
vite, mais vingt fois plus de texte. Ce bavardage n'est noté par aucun critère ;
il ne coûte que du temps.

#### Le plancher, et ce qu'il révèle du sourcing

`qwen3:0.6b` n'obtient que 1,2 point de plus que l'absence de modèle. Il gagne
pourtant les **deux critères de sourcing**, comme ses aînés — un modèle de six
cents millions de paramètres sait donc recopier correctement une référence que
le RAG lui a fournie.

Cela oblige à nuancer la conclusion ci-dessus : l'apport mesuré n'est pas celui
du modèle seul, c'est celui du **couple RAG et modèle**. La recherche
documentaire trouve le passage ; le modèle n'a qu'à le reporter sans le
déformer, et c'est à la portée du plus petit d'entre eux. Ce que les modèles
plus grands ajoutent, c'est la capacité à **nommer les actifs** et à **enchaîner
les vagues** — deux critères sur lesquels `qwen3:0.6b` s'effondre, à 0,08 et 0,00.

#### Sur le déterminisme

Trois configurations sur quatre donnent un écart-type **nul** sur les trois
répétitions. Seule `qwen3:8b` varie, légèrement — 96,6 puis 96,2 puis 96,2 — la
première exécution se détachant des deux suivantes, motif déjà observé lors de
la campagne précédente.

Température nulle et graine fixe ne suffisent donc pas à garantir l'identité
stricte des répétitions, même sur une seule machine. Le §6.4 en tire les
conséquences pour un auditeur.

Les **durées**, elles, varient dans toutes les configurations avec modèle :
±13,8 % pour (b), ±21,6 % pour (c). Le déterminisme porte sur la sortie, jamais
sur le temps de calcul.

### 6.3 Pourquoi le rappel chute de 100,0 % à 52,9 %

C'est le résultat le plus instructif du travail, et celui qui mérite le moins
d'excuses. Trente-trois actifs de la variante B échappent à l'inventaire.

**Le taux global est trompeur : il agrège deux régimes opposés.** La
ventilation par type d'actif, exigée par le sujet et calculée depuis
`results/raw/si_payroll_B.json`, les sépare nettement.

| Type d'actif | Rappel A | Rappel B | Précision B |
|---|---|---|---|
| Certificats | 100,0 % (10/10) | **100,0 %** (7/7) | 100,0 % |
| Matériel associé | 100,0 % (11/11) | 68,8 % (11/16) | 91,7 % |
| Protocoles | 100,0 % (7/7) | 54,5 % (6/11) | 100,0 % |
| Algorithmes | 100,0 % (26/26) | **36,1 %** (13/36) | 100,0 % |

L'inventaire **généralise parfaitement là où il décode une structure et
s'effondre là où il reconnaît un vocabulaire.** Un certificat X.509 a la même
forme partout : l'analyseur le décode, et le rappel reste entier sur un système
jamais vu. Un algorithme n'existe, pour l'outil, que sous la forme d'un nom
inscrit dans un catalogue — et la variante B en emploie que ce catalogue ignore.

**La seconde surprise est que les actifs manqués ne sont pas les actifs
dissimulés.** Vingt-quatre des trente-trois sont déclarés **visibles** dans la
vérité terrain ; neuf seulement sont cachés, répartis entre fichier d'exemple
d'environnement, configuration indirecte, dépendance déclarée, clé en dur, code
mort et sauvegarde. L'outil ne bute pas sur les pièges tendus : il bute sur
l'ordinaire qu'il ne connaît pas.

Par famille de ressource, les trente-trois manques se répartissent ainsi :
treize dans le code applicatif Python, six dans la configuration TLS nginx,
quatre dans la configuration SSH, quatre dans les sauvegardes, trois dans une
configuration héritée, deux dans les dépendances déclarées et un dans les
certificats et clés. Vingt-trois des trente-trois sont des algorithmes.

Trois familles de causes se dégagent.

**Des primitives que la variante A ne contenait pas.** Argon2id, scrypt,
HKDF-SHA256, ChaCha20-Poly1305, AES-CCM, CMAC-AES, RIPEMD-160, RSA-PSS-2048,
PAdES-B-T. L'analyseur syntaxique reconnaît les primitives qu'on lui a apprises,
et on les lui a apprises en écrivant la variante A. Il ne les devine pas.

**Des listes de valeurs lues comme une seule déclaration.** Face à
`ssl_ciphers A:B:C` ou `KexAlgorithms x,y,z`, les analyseurs relèvent la
première valeur et ignorent les suivantes. **Sept** actifs sont manqués pour
cette seule raison, identifiables un par un : PAY-29 et PAY-30 dans
`ssl-commun.conf`, PAY-39 et PAY-40 dans `sirh-legacy.conf`, PAY-44, PAY-45 et
PAY-47 dans `sshd_config`. Sept actifs sur soixante-dix font exactement dix
points de rappel. C'est la limite déclarée au §9.2.

**Des fichiers de configuration d'un format non prévu.** `legacy/convertisseur.conf`
et `backups/sauvegarde.conf` portent chacun trois actifs, dans des fichiers dont
ni le nom ni la syntaxe ne ressemblent à ce que la variante A proposait.

**La leçon vaut au-delà de ce projet.** Un inventaire cryptographique outillé ne
mesure pas la cryptographie d'un système : il mesure l'intersection entre cette
cryptographie et le vocabulaire de l'outil. Sur le système qui a servi à écrire
l'outil, les deux coïncident et le rappel atteint 100 %. Sur un système écrit
par quelqu'un d'autre, l'écart apparaît — et c'est précisément pourquoi le sujet
impose une seconde variante non vue.

**Ce que l'outil ne fait pas, en revanche, c'est inventer.** La précision reste
à 97,4 % sur la variante B, avec un unique faux positif — et elle atteint
**100 % sur les algorithmes et les protocoles**, précisément les deux types où
le rappel s'effondre. Face à l'inconnu, il se tait. Pour un inventaire destiné à fonder un plan de migration, c'est la moins
mauvaise des deux défaillances : un actif manqué se découvre au prochain
passage, un actif inventé fait perdre du temps et de la crédibilité.

### 6.4 Ce que la reproductibilité permet d'affirmer

Le §7.6 distingue deux natures de résultat ; voici ce que cette distinction
autorise à écrire.

Les valeurs de l'inventaire, du CBOM, du score de risque et du démonstrateur
sont **vérifiables par un tiers au bit près**. Un auditeur qui obtient l'archive
et lance une commande doit retrouver exactement 57 trouvailles, exactement 100,0 %
de rappel sur A, exactement 11 144 octets de chaîne de certificats. Un écart est
un défaut, et `AUDIT.md` le dit en ces termes.

Les valeurs dépendant du modèle ne sont vérifiables **qu'en distribution**, et
dans des tolérances déclarées. Le plan produit sur une autre machine ne sera pas
le nôtre. Ce que l'auditeur peut vérifier, c'est que le dispositif produit un
plan, qu'il porte trois vagues renseignées, et que son score tombe dans
l'intervalle annoncé.

Confondre les deux serait la faute la plus grave que ce rapport pourrait
commettre : promettre la reproductibilité d'un chiffre qui n'est reproductible
qu'en espérance.

### 6.5 Ce que l'étude ne permet pas de conclure

**Que les agents « font mieux » en général.** L'ablation compare quatre
configurations sur un système, avec une grille que nous avons écrite. Elle
établit ce que les agents apportent *sur cette tâche, mesurée ainsi*.

**Qu'un modèle plus grand fait mieux.** Les campagnes successives ont montré
l'ordre s'inverser deux fois selon des détails de schéma et de prompt qui
n'avaient rien à voir avec la taille des modèles. La leçon n'est pas que le gros
modèle gagne — c'est que **le classement de trois modèles sur une tâche
structurée mesure autant la qualité de la spécification que celle des modèles**.
Le §8.4 documente ce que coûte une spécification incomplète.

**Que les durées se transportent.** Elles décrivent quatre cœurs sans
accélérateur. Un autre matériel donnerait d'autres chiffres, sans rien changer
aux scores.

---

## 7. Science ouverte : reproductibilité, auditabilité et qualité logicielle

### 7.1 Le principe, et ce qu'il coûte

Le sujet pose une règle sans appel : un résultat qu'un tiers ne peut pas
vérifier n'est pas considéré comme établi, et tout projet non reproductible
depuis sa version archivée voit sa note plafonnée. L'auditeur doit pouvoir
obtenir l'archive, lancer une commande, et retrouver les valeurs annoncées —
sans échanger un mot avec l'auteur.

Cette contrainte a façonné le projet davantage qu'aucune autre. Elle explique
des choix qui, isolément, paraîtraient excessifs : la graine fixée à 42, la
température nulle, l'omission délibérée de l'horodatage et du numéro de série
dans le CBOM — qui le feraient changer à chaque exécution —, et la régénération
de la PKI à graine fixe plutôt que le versionnement de clés.

### 7.2 Une installation en cinq commandes, une exécution en une

Depuis un clone vierge : cloner, installer `uv`, installer Ollama, `make
install`, `make reproduce`. Le sujet en autorise cinq au plus ; il en faut
exactement cinq, dont deux sautables si les outils sont déjà présents.

`make reproduce` ne suppose rien d'acquis. Il fige l'environnement, télécharge
et vérifie les modèles, contrôle le corpus de standards par empreinte, régénère
la PKI, reconstruit l'index sémantique, évalue les deux variantes du système
d'information, mesure le démonstrateur post-quantique, lance un audit complet du
copilote, agrège les résultats et régénère le site.

L'ordre des cibles n'est pas cosmétique : `bench` doit précéder `audit`, qui
doit précéder l'agrégation des métriques. Un `make -j` romprait cet invariant en
silence, d'où la directive `.NOTPARALLEL` déclarée dans le `Makefile`.

Mesuré le 7 décembre 2026 sur la machine de référence : **33 min 36 s**, dont
25 min 41 s pour le seul audit du copilote, et **173 Mio** de mémoire résidente
de pointe. Cette mémoire est celle du pipeline : le serveur de modèles est un
service distinct, hors de l'arbre de processus mesuré, et charge 2,5 Go pour
`qwen3:4b`.

La mesure n'a pas été prise avec `/usr/bin/time -v`, comme prévu initialement :
le paquet GNU `time` n'est pas installé sur la machine de référence, ni sur une
Debian minimale, et la commande échoue avant même de lancer `make`. `AUDIT.md`
donne à la place un équivalent de huit lignes n'utilisant que la bibliothèque
standard de Python, et qui relève la même grandeur — `ru_maxrss` du même arbre de
processus.

**Les temps dépendent de l'alimentation de la machine hôte**, et cette dépendance
a été quantifiée : le même banc donne un rapport de ×1,55 sur l'hôte et ×1,70
dans le conteneur entre batterie et secteur. Plus gênant pour qui reproduit en
machine virtuelle, `/proc/cpuinfo` annonce la **même** fréquence dans les deux
états : l'invité ne peut pas détecter le bridage de son hôte par introspection.
Reproduire les rapports ne demande rien de particulier ; reproduire les temps
suppose de brancher la machine.

### 7.3 Environnement figé

Trois niveaux de verrouillage, du plus léger au plus strict.

**La version de Python** est déclarée dans `.python-version` — 3.12 — et `uv`
la télécharge lui-même, de sorte que le projet ne dépend pas du Python de la
distribution hôte.

**Les dépendances** sont verrouillées dans `uv.lock`, long de plus de deux mille
lignes, et toute installation passe par `uv sync --locked` : une résolution qui
s'écarterait du verrou échoue au lieu de passer inaperçue.

**Un conteneur** fige l'environnement complet, sur la même base que la machine
de développement — Debian 13 « Trixie », qui fournit l'OpenSSL 3.5 requis par les
primitives post-quantiques. La version d'`uv` y est épinglée explicitement plutôt
que suivie en « latest ».

Deux limites sont déclarées plutôt que masquées. Le tag de l'image de base n'est
pas épinglé par empreinte. Et les cibles qui bâtissent le conteneur du
démonstrateur ne peuvent pas s'exécuter *dans* cette image, faute de Docker
imbriqué : elles supposent Docker sur la machine hôte.

### 7.4 Intégration continue

Trois tâches indépendantes à chaque poussée.

| Tâche | Ce qu'elle garantit |
|---|---|
| Tests et couverture | installation depuis le verrou, suite complète, seuil de couverture sur le paquet des outils déterministes |
| Détection de secrets | `gitleaks` sur tout l'arbre, avec une exception par chemin limitée aux deux systèmes fictifs |
| Évaluation réduite | `make reproduce-small` sur un modèle minuscule, dont les métriques sont publiées comme artefact |

La couverture mesurée est de 86 % sur le paquet des outils déterministes, pour
un seuil exigé de 70 %. L'exception de
détection de secrets mérite un mot : les deux systèmes d'information fictifs
contiennent des secrets **délibérément plantés**, puisque les retrouver est
précisément ce que le copilote doit savoir faire. L'exception porte sur leurs
chemins, et non sur les empreintes des trouvailles — ces dernières incorporant
le SHA du commit, elles cesseraient de correspondre en silence après toute
réécriture d'historique.

La troisième tâche est la plus intéressante : elle rejoue une version réduite de
`make reproduce` sur une machine qui n'est pas la nôtre, et publie ses métriques.
C'est une vérification de reproductibilité externe, exécutée à chaque poussée.

### 7.5 Auditabilité

`AUDIT.md` décrit la procédure qu'un tiers doit suivre, avec les valeurs
attendues et leurs tolérances. `results/metrics.json` porte chaque valeur citée
dans ce rapport, et l'annexe A en donne la clé. `results/ENVIRONMENT.json`
enregistre la machine, les versions d'OpenSSL, d'OpenSSH, d'`uv` et le commit.
Les CBOM complets sont versionnés dans `out/`, consultables sans rien exécuter.

Quatre identifiants ne peuvent exister qu'après la publication de la version :
le DOI Zenodo, l'empreinte SHA-256 de l'archive, celle de la clé publique de
signature et l'adresse de l'exécution d'intégration continue sur le tag. Ils
sont portés par la fiche de dépôt et par l'enregistrement Zenodo de la version
`v1.0.0`, et non par ce document, qui est archivé *dans* cette version — un
fichier ne peut pas contenir l'empreinte de l'archive qui le contient.

### 7.6 Ce que la reproductibilité ne couvre pas

Il faut distinguer deux natures de résultat, et le rapport serait malhonnête de
les présenter sous la même garantie.

**La chaîne déterministe se rejoue à l'identique sur une machine étrangère.**
Inventaire, CBOM, score de Mosca, mesures du démonstrateur : testé sur une
distribution différente, avec d'autres versions d'OpenSSL, d'OpenSSH et d'`uv`,
l'ensemble des valeurs contrôlées est ressorti identique.

**La sortie du modèle de langage, non.** Malgré une graine fixe et une
température nulle, le plan produit sur une autre machine diffère du nôtre par
ses intitulés, ses priorités, ses efforts et ses références. Le déterminisme du
décodage glouton ne survit pas à un changement de moteur d'inférence, de
quantification ou de taille de lot.

Cette limite n'est pas un échec : c'est une propriété de l'objet. Elle impose
seulement de dire quelles valeurs sont rejouables au bit près et lesquelles ne
le sont qu'en distribution. `AUDIT.md` déclare les secondes avec leurs
tolérances, mesurées sur trois répétitions.

### 7.7 Licences et publication

Le code est sous **Apache-2.0**, la documentation et les données sous **CC BY
4.0**, conformément au sujet. Les deux fichiers de licence accompagnent l'archive,
et `pyproject.toml` les déclare. Les métadonnées d'archivage — titre, auteur,
ORCID, mots-clés, licence — sont portées par `.zenodo.json` et `CITATION.cff`,
tous deux engendrés par un script qui refuse d'écrire une valeur qu'il ne peut
pas vérifier contre une source du dépôt.

---

## 8. Ce que nous avons cassé et corrigé

Cette section n'est pas un exercice de modestie. Chacun des défauts qui suivent
produisait un résultat **plausible et faux**, et aucun n'aurait été détecté par
la relecture : il a fallu, à chaque fois, confronter une affirmation à une
mesure. Les publier, c'est permettre à un lecteur de juger ce que valent les
chiffres des sections précédentes.

### 8.1 Une grille qui récompensait l'absence de contenu

La grille d'ablation notait `trois_vagues` par `len(vagues) / 3`, sans borne
supérieure : quatre vagues valaient 1,33, soit davantage que le maximum du
critère, et le score global pouvait dépasser 100 %. Le critère `dependances`
testait la simple non-vacuité de la liste, donc récompensait n'importe quel
texte. Un plan **ne nommant aucun actif** obtenait 90,5 %.

Le défaut avantageait systématiquement les configurations avec modèle, c'est-à-dire
exactement la conclusion que l'étude était censée établir.

La pénalité est devenue symétrique et bornée, une dépendance doit désormais
désigner une autre vague, et une vague doit nommer au moins un actif pour être
comptée. La configuration de référence, elle, est restée à 71,4 % : la
correction n'a rien changé à ce qu'elle mesurait.

### 8.2 Un échec enregistré comme un succès

Lorsque la génération du plan échoue, l'Architecte produit un plan de repli sans
aucune vague, et le processus se termine avec un code de retour nul. La campagne
jugeait sur ce seul code : l'exécution était comptée « ok » et son score de 0 %
entrait dans la moyenne.

Conséquence : une configuration qui n'avait rien produit tirait vers le bas la
moyenne des configurations avec modèle, et l'on aurait conclu que les agents
font moins bien qu'une heuristique — alors qu'ils n'avaient rien produit du
tout.

Un plan sans vague est désormais un **échec de mesure**, exclu des moyennes et
compté séparément ; le nombre d'échecs est publié à côté de chaque moyenne. Et
un garde-fou dans l'orchestrateur arrête l'audit sur un plan inexploitable,
indépendamment de ce que répond la validation humaine.

### 8.3 Une campagne « reprenable » qui ne l'était pas

La documentation du script affirmait qu'une exécution dont le résultat existe
déjà est reprise au lieu d'être rejouée. Nous nous en servions pour accepter des
campagnes de plusieurs heures.

La branche de reprise appelait **la même fonction** que la branche d'exécution :
elle imprimait « déjà fait, repris depuis… » puis relançait le calcul. La
propriété était fausse depuis l'origine.

Elle a été découverte par une incohérence de trois chiffres : une répétition
mesurée à 1 993,5 s le matin ressortait à 1 974,5 s après une « reprise », et un
fichier de trace neuf avait été écrit. L'interprétation du fichier de résultat a
été extraite dans une fonction propre, que la reprise appelle seule ; un fichier
dépourvu de durée mesurée fait refuser la reprise plutôt qu'injecter un zéro
dans la moyenne.

### 8.4 Noter les modèles sur une consigne jamais donnée

C'est le plus instructif, et le plus coûteux : il invalidait le résultat central
du §5.2.

Les deux configurations avec modèle perdaient exactement deux critères sur sept,
toujours les mêmes — le nombre de vagues et la couverture des actifs prioritaires
— pour une cause unique : le champ `actifs` des vagues restait vide. Et la
configuration `qwen3:8b` échouait trois fois sur trois, en consommant une
demi-heure de calcul par tentative.

Un banc d'essai a isolé la cause en rejouant l'appel réel de l'Architecte. À
modèle, contexte et prompt identiques, la génération **libre** énumérait les
actifs avec leur chemin exact ; la génération **contrainte par le schéma** ne les
écrivait pas. Les champs `actifs` et `effort_jours` portaient une valeur par
défaut : ils étaient donc facultatifs dans le schéma JSON, et un décodage
contraint saute ce qui est facultatif. Le modèle ne désobéissait pas — nous lui
disions que c'était optionnel.

Le même banc a montré la sortie structurée recopiant le résumé de risque entier
dans le champ de synthèse avant d'aborder la première vague, puis produisant six
vagues. D'où les 4 424 jetons produits sans jamais refermer le JSON. Le prompt ne
demandait nulle part trois vagues, alors que le sujet les exige et que la grille
les note.

Les champs notés par la grille sont devenus obligatoires dans le schéma, la
synthèse est bornée, et chaque champ a reçu une consigne dédiée **avec un exemple
de format** — le seul champ que les deux modèles remplissaient correctement
étant le seul qui en avait un.

Aucun paramètre d'échantillonnage n'a été modifié. La correction a suffi.

**L'effet mesuré**, sur les quatre configurations remesurées ensemble :

| | Avant | Après |
|---|---|---|
| (a) aucun modèle | 71,4 % | 71,4 % |
| (b) `qwen3:4b` | 42,9 % | **98,1 %** |
| (c) `qwen3:8b` | échec ×3 | **96,3 %** |
| (d) `qwen3:0.6b` | 57,1 % | **72,6 %** |

La référence déterministe est inchangée, ce qui est la preuve que la grille n'a
pas été rendue plus clémente : elle note exactement comme avant. Ce qui a changé,
c'est ce que nous demandions.

### 8.5 Deux diagnostics erronés avant le bon

Il serait malhonnête de présenter le §8.4 comme une déduction limpide. Deux
explications ont été avancées avant, et toutes deux étaient fausses.

La première : le modèle serait trop lent pour la machine. Elle reposait sur un
débit cité de mémoire, inférieur d'un tiers au débit réel, et elle s'effondre
dès qu'on le mesure — à 2,6 jetons par seconde, la borne de temps autorise plus
de sept mille jetons, et un plan en trois vagues n'en pèse pas mille deux cents.

La seconde : le décodage glouton provoquerait une boucle de répétition, ce que
la documentation de l'éditeur annonce explicitement. Le banc a mesuré 9 à 29 %
de répétition selon les profils — des valeurs normales pour des listes à puces —
et la sortie brute montrait un plan parfaitement sensé. L'avertissement existe,
mais il ne décrivait pas notre cas.

Les deux fois, c'est l'utilisateur du système qui a refusé l'explication :
qu'un modèle plus grand fasse systématiquement moins bien devait alerter, pas
satisfaire.

### 8.6 Des métriques publiées écrasées par un artefact de banc

`results/metrics.json` est l'agrégat publié. Or l'outil de mesure du
Démonstrateur écrit son propre résultat sous ce même nom. Toute exécution du
copilote postérieure à une agrégation détruisait donc silencieusement le fichier
publié — constaté quatre fois.

L'ordre des cibles dans `make reproduce` protège la chaîne nominale, et
`.NOTPARALLEL` interdit qu'une exécution parallèle le rompe. La collision de noms
elle-même reste à supprimer.

### 8.7 Ce que ces défauts ont en commun

Aucun n'était une erreur de calcul. Tous étaient des **écarts entre ce que le
code faisait et ce que nous affirmions qu'il faisait** : une documentation qui
promettait une reprise inexistante, une grille qui notait une exigence jamais
formulée, un code de retour pris pour un succès, un schéma qui déclarait
facultatif ce que l'on exigeait.

Un seul remède a fonctionné à chaque fois : confronter l'affirmation au fichier.
Les sept chiffres cités de mémoire au cours du travail étaient faux tous les
sept — y compris pendant la rédaction de ce rapport, où une durée de campagne
inventée a failli être publiée avant d'être confrontée au fichier.

---

## 9. Limites, menaces à la validité et suites

### 9.1 Nous avons écrit l'épreuve et la correction

C'est la menace la plus sérieuse à la validité de ce travail, et aucune
précaution ne la lève complètement : **les deux systèmes d'information, leur
vérité terrain et la grille qui note les plans sont de notre main.** Un rappel
de 100 % mesure la rencontre entre des outils et des actifs écrits par la même
personne.

Trois précautions l'atténuent sans l'abolir.

La variante B a été construite **après le gel des outils**, avec une autre
arborescence, d'autres technologies et d'autres procédés de dissimulation. Son
rappel de 52,9 % est la meilleure preuve que la précaution a mordu : si elle
avait été écrite avec les mêmes réflexes que A, elle aurait obtenu le même score.

La grille d'ablation tire ses critères des **mots du sujet**, non de ce que nos
agents savent faire, et la configuration de référence n'y bénéficie d'aucune
indulgence — elle y obtient d'ailleurs le meilleur score.

Enfin, les défauts trouvés dans notre propre grille sont publiés au §8 plutôt
que corrigés en silence.

### 9.2 Limites de l'inventaire

**Les listes ne sont pas lues élément par élément.** Les analyseurs de
configuration nginx et SSH relèvent la déclaration d'une directive mais ne
décomposent pas toujours la liste de valeurs qu'elle porte. Sept actifs de la
variante B y échappent, soit environ dix points de rappel. Le défaut est
documenté et **assumé plutôt que corrigé** : le corriger imposerait de réécrire
la vérité terrain de la variante A et de republier sa précision de référence,
c'est-à-dire de changer l'étalon après avoir vu les résultats.

**Trois faux positifs de granularité fine** sur la variante A correspondent à des
actifs réels, mais non catalogués séparément dans la vérité terrain. Les
« corriger » gonflerait artificiellement la précision ; ils sont donc conservés
et décrits au §2.2.

### 9.3 Limites de la généralisation

Le travail mesure **deux systèmes fictifs, sur une machine, avec une famille de
modèles**. Rien n'autorise à transporter le rappel de 100 % sur un système
d'information réel, dont la taille, l'hétérogénéité et l'histoire n'ont rien de
commun avec deux arborescences construites pour l'exercice.

Les durées, elles, sont liées à une machine sans accélérateur : quatre cœurs
virtuels et quinze gigaoctets. Elles disent ce que coûte le copilote sur le
matériel que le sujet impose — un ordinateur portable sans carte graphique —, pas
ce qu'il coûterait ailleurs.

### 9.4 Limites de la reproductibilité

Le §7.6 les détaille : la chaîne déterministe se rejoue à l'identique sur une
machine étrangère, la sortie du modèle non, malgré graine fixe et température
nulle. S'y ajoute une limite d'empaquetage : le tag de l'image de base du
conteneur n'est pas épinglé par empreinte, et les cibles qui bâtissent le
conteneur du démonstrateur supposent Docker sur la machine hôte.

### 9.5 Ce qu'un prolongement devrait attaquer en premier

Par ordre de valeur décroissante.

**La lecture des listes de configuration**, qui rendrait une dizaine de points de
rappel sur la variante non vue. C'est le gain le plus net pour l'effort le plus
faible, et c'est la faiblesse que le §2.2 expose.

**Un second langage**, Java ou Go. L'architecture s'y prête : les outils
d'inventaire produisent tous le même type de trouvaille, un analyseur
supplémentaire s'ajoute sans toucher ni au CBOM ni au score de risque.

**Un `semgrep` réel** en complément de l'analyseur syntaxique écrit pour le
projet, qui émettrait les mêmes trouvailles.

**L'export vers un outil de gestion de nomenclature**, immédiat puisque le CBOM
est du CycloneDX 1.6 standard.

**Une durée de confidentialité différenciée par catégorie d'usage.** Le paramètre
*x* de l'inégalité de Mosca vaut aujourd'hui dix ans pour tous les actifs, ce qui
est défendable pour un système de facturation soumis à une rétention légale
longue, mais grossier. Une table par catégorie affinerait la priorisation sans
rien changer au mécanisme.

---

## Références

Le corpus indexé localement, sur lequel l'Architecte appuie ses recommandations,
comprend six documents. Leurs empreintes figurent dans
`data/standards/SHA256SUMS.txt`, ce qui permet à un auditeur de vérifier qu'il
lit les mêmes textes que nous.

**[1]** NIST. *FIPS 203 — Module-Lattice-Based Key-Encapsulation Mechanism
Standard.* Federal Information Processing Standards Publication, publié le
13 août 2024. DOI : [10.6028/NIST.FIPS.203](https://doi.org/10.6028/NIST.FIPS.203).
Corpus : `FIPS-203-ML-KEM.pdf`.

**[2]** NIST. *FIPS 204 — Module-Lattice-Based Digital Signature Standard.*
Federal Information Processing Standards Publication, publié le 13 août 2024.
DOI : [10.6028/NIST.FIPS.204](https://doi.org/10.6028/NIST.FIPS.204).
Corpus : `FIPS-204-ML-DSA.pdf`.

**[3]** NIST. *FIPS 205 — Stateless Hash-Based Digital Signature Standard.*
Federal Information Processing Standards Publication, publié le 13 août 2024.
DOI : [10.6028/NIST.FIPS.205](https://doi.org/10.6028/NIST.FIPS.205).
Corpus : `FIPS-205-SLH-DSA.pdf`.

**[4]** MOODY D., PERLNER R., REGENSCHEID A., ROBINSON A., COOPER D. *NIST IR
8547 — Transition to Post-Quantum Cryptography Standards.* NIST Internal Report.
DOI : [10.6028/NIST.IR.8547](https://doi.org/10.6028/NIST.IR.8547).
Corpus : `NIST-IR-8547-transition.pdf`.

**[5]** ANSSI. *Avis de l'ANSSI sur la migration vers la cryptographie
post-quantique (suivi 2023).* 21 décembre 2023. Addendum à la publication de
2022. Corpus : `ANSSI-avis-migration-2023.pdf`.

**[6]** ANSSI. *Transition post-quantique de TLS 1.3.* Fiche technique
ANSSI-FT-115, 2 février 2026. Corpus : `ANSSI-FT-11-TLS-1.3.pdf`.

**Précisions sur ces références.**

[4] existe en deux versions, et la distinction n'est pas cosmétique : le projet
public initial date du 12 novembre 2024, la version **finale** du 27 octobre
2026. Le corpus télécharge la finale —
`nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf`, DOI 10.6028/NIST.IR.8547 —
dont l'empreinte est figée dans `data/standards/SHA256SUMS.txt`. C'est elle que
ce rapport cite.

[6] porte l'identifiant **ANSSI-FT-115**, « Transition post-quantique de
TLS 1.3 », version 1.0 du 2 février 2026. Le fichier du corpus se nomme
`ANSSI-FT-11-TLS-1.3.pdf` : la référence y est tronquée. Le nom est conservé en
l'état parce qu'il figure dans les empreintes figées, dans l'index documentaire
et dans les traces d'agents déjà publiées, qu'un renommage invaliderait. Le
signaler coûte une phrase ; le corriger coûterait la cohérence des artefacts.

[5] est l'avis de suivi de l'ANSSI du 21 décembre 2023.

**Références hors corpus citées dans ce rapport.**

[7] M. Mosca, *Cybersecurity in an era with quantum computers: will we be
ready?*, Cryptology ePrint Archive, Paper 2015/1075, 2015,
`eprint.iacr.org/2015/1075` — formulation d'origine de l'inégalité, où *x* est
nommée « security shelf-life ».

[8] *CycloneDX Bill of Materials Specification*, version 1.6, OWASP Foundation,
`cyclonedx.org` — schéma contre lequel chaque CBOM produit est validé.

---

## Annexe A — Traçabilité des valeurs citées

Chaque valeur citée dans ce rapport se retrouve dans `results/metrics.json`.

| Valeur citée | Clé dans `metrics.json` |
|---|---|
| Rappel, précision, actifs détectés par SI | `resultats.<si>.evaluation` |
| Faux positifs et faux négatifs détaillés | `resultats.<si>.evaluation.faux_*` |
| Résumé par SI | `resume.<si>` |
| Tailles de signatures, clés et certificats | `resultats.bench_pqc.agrege.tailles_octets` |
| Temps de génération, signature, vérification | `resultats.bench_pqc.agrege.temps_op_us` |
| Chaîne de certificats et volume de poignée de main | `resultats.bench_pqc.agrege.chaine_octets` |
| Débits de poignée de main | `resultats.bench_pqc.agrege.handshake_cps` |
| Surcoûts et rapports | `resultats.bench_pqc.agrege.surcouts` |
| Version d'OpenSSL du banc | `resultats.bench_pqc.agrege.environnement.openssl` |
| Conditions du banc | `resultats.bench_pqc.{mesure_le,repetitions,duree_s_par_configuration}` |
| Ablation : scores et durées par configuration | `results/raw/ablation.json`, clé `configurations` |

---

*Source de ce rapport : `docs/rapport.md`, versionnée dans le dépôt. Le PDF
déposé en est le rendu.*
