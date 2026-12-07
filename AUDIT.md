# Procédure d'audit

> Projet individuel n° 7 — Quantum-Ready — `pqc-copilot`
> Ce document permet à un tiers de vérifier les résultats annoncés **sans échange
> avec l'auteur**. Il suit, étape par étape, la liste de contrôle de l'annexe B du
> recueil des sujets.

---

## 1. Ce que cette procédure établit

Un résultat qui ne peut pas être vérifié par un tiers n'est pas établi. L'audit
consiste donc à obtenir la version archivée, à vérifier son intégrité, à la
rejouer par une commande unique, et à confronter les valeurs obtenues à celles
annoncées — chacune avec sa tolérance et sa justification.

Trois natures de valeurs sont distinguées tout au long du document, car elles ne
se vérifient pas de la même façon :

| Nature | Attendu | Exemple |
|---|---|---|
| **Déterministe** | identique à l'unité près, sur toute machine | rappel de l'inventaire, taille d'une signature ML-DSA |
| **Dépendant de la machine** | dans une tolérance mesurée | débit de poignée de main, temps par opération |
| **Dépendant du modèle** | dans une tolérance mesurée sur trois répétitions | note du plan de migration |

---

## 2. Prérequis

| Élément | Exigence | Vérification |
|---|---|---|
| Mémoire | 16 Go (8 Go suffisent pour `reproduce-small`) | `free -h` |
| Processeur | 4 cœurs, pas de GPU requis | `nproc` |
| Disque | 15 Go libres (modèles de langue compris) | `df -h .` |
| OpenSSL | ≥ 3.5 (primitives post-quantiques) | `openssl version` |
| OpenSSH | ≥ 9.9 (échange hybride `mlkem768x25519-sha256`) | `ssh -V` |
| Docker | démon accessible sans `sudo` | `docker run --rm hello-world` |
| Ollama | installé et démarré | `ollama --version` |
| `uv` | gestionnaire de l'environnement Python | `uv --version` |
| Réseau | requis une fois : corpus de standards et modèles | — |

**Docker est requis sur l'hôte.** Le `Dockerfile` à la racine fige l'environnement
Python du projet, mais les cibles qui bâtissent le conteneur du démonstrateur TLS
(`demo-build`, `demo-certs`, `demo-chain`) ne s'exécutent pas *à l'intérieur* de ce
conteneur : elles supposent Docker sur la machine hôte. Cet écart est assumé et
documenté au §9.

---

## 3. Étape 1 — Obtenir la version archivée

Deux chemins équivalents. Le second fait foi.

```bash
# Depuis le dépôt, au tag de la version publiée
git clone https://github.com/crls-cyber/pqc-copilot.git
cd pqc-copilot && git checkout v1.0.0
```

```bash
# Depuis l'archive Zenodo, qui porte le DOI
# DOI : celui de la version v1.0.0, porté par la fiche de dépôt et par
# l'enregistrement Zenodo. Un fichier archivé ne peut pas contenir l'identifiant
# attribué à l'archive qui le contient.
unzip pqc-copilot-v1.0.0.zip && cd pqc-copilot-v1.0.0
```

L'archive Zenodo et le tag `v1.0.0` désignent le **même arbre de fichiers**. La
vérification est au §4.

---

## 4. Étape 2 — Vérifier l'intégrité et la signature

Le dépôt publie `SHA256SUMS` (empreintes des artefacts de référence) et
`SHA256SUMS.minisig` (sa signature), ainsi que la clé publique `minisign.pub`.

```bash
# 1. Les empreintes correspondent aux fichiers
sha256sum -c SHA256SUMS
```

```bash
# 2. La signature de SHA256SUMS est valide
minisign -Vm SHA256SUMS -p minisign.pub
```

Attendu : `Signature and comment signature verified`.

Clé publique, à comparer à l'œil avec `minisign.pub` :

```
RWQavveGfO3+Wp9qirUIov1LysCWK4jzbMeTGOfgv3JAkkjXyQldWMrK
```

Identifiant de clé : `5AFEED7C86F7BE1A`. La vérification peut aussi se faire
sans le fichier :

```bash
minisign -Vm SHA256SUMS -P RWQavveGfO3+Wp9qirUIov1LysCWK4jzbMeTGOfgv3JAkkjXyQldWMrK
```

Si `minisign` n'est pas disponible : `apt install minisign` (Debian ≥ 12) ou
[jedisct1/minisign](https://github.com/jedisct1/minisign). La clé publique est
aussi lisible en clair dans `minisign.pub` ; sa comparaison avec l'empreinte
ci-dessus se fait à l'œil, ce document faisant partie de l'archive signée.

```bash
# 3. L'archive Zenodo correspond bien à cette version
sha256sum pqc-copilot-v1.0.0.zip
```

L'empreinte attendue figure sur l'enregistrement Zenodo lui-même, qui la publie
pour chaque fichier déposé. Elle ne peut pas figurer ici : ce document fait
partie de l'archive dont il donnerait l'empreinte. La garantie d'intégrité
interne est assurée par `SHA256SUMS` et sa signature, vérifiables hors ligne.

---

## 5. Étape 3 — Reproduire

```bash
make reproduce
```

Une seule commande, aucune intervention. Elle installe l'environnement figé
depuis `uv.lock`, télécharge et vérifie le corpus de standards, régénère les PKI
des deux systèmes d'information fictifs, exécute les inventaires, bâtit le
démonstrateur TLS, mesure le banc post-quantique, démontre l'échange SSH hybride,
lance **un audit complet du copilote à cinq agents**, capture l'environnement,
agrège les métriques et régénère la page de résultats.


| | Valeur annoncée |
|---|---|
| Durée | 33 min 36 s, dont 25 min 41 s pour le seul audit du copilote |
| Mémoire de pointe | 173 Mio — **pipeline seul** ; le serveur de modèles est un service distinct, hors de l'arbre de processus mesuré, et charge 2,5 Go pour `qwen3:4b` |
| Matériel de référence | Debian 13.7, noyau 6.12.117, 4 vCPU, 15,6 Go, **sur secteur** (`results/ENVIRONMENT.json`) |

Pour mesurer durée et mémoire sur votre machine :

```bash
python3 - <<'PY'
import resource, subprocess, time
t0 = time.monotonic()
code = subprocess.run(["make", "reproduce"]).returncode
d = time.monotonic() - t0
u = resource.getrusage(resource.RUSAGE_CHILDREN)
print(f"code {code}  duree {int(d)//60} min {int(d)%60} s  "
      f"pointe {u.ru_maxrss/1024:.0f} Mio")
PY
```

> `/usr/bin/time -v` serait plus direct, mais le paquet GNU `time` **n'est pas
> installé** sur la machine de référence ni sur une Debian minimale : la commande
> échoue avec « Aucun fichier ou dossier de ce nom » avant même de lancer `make`.
> L'extrait ci-dessus n'exige que la bibliothèque standard de Python.
> `ru_maxrss` y est la même grandeur que le « Maximum resident set size » de
> `/usr/bin/time -v`, et porte sur le même arbre de processus — donc hors serveur
> de modèles dans les deux cas.

> **Les temps dépendent de l'alimentation de la machine hôte.** Mesuré sur cette
> machine : le même banc donne un rapport de **×1,55 sur l'hôte et ×1,70 dans le
> conteneur** entre batterie et secteur. Les tailles, elles, sont invariantes.
> En machine virtuelle, `/proc/cpuinfo` annonce la **même** fréquence dans les
> deux états : le bridage de l'hôte n'est pas observable depuis l'invité
> autrement que par une mesure. Reproduire les temps suppose donc de brancher la
> machine ; reproduire les rapports ne le suppose pas.

Variante courte, sans modèle lourd, utilisée par l'intégration continue :

```bash
make reproduce-small
```

Elle exerce la même chaîne avec `qwen3:0.6b` et **tolère** l'absence d'Ollama :
l'audit est alors sauté avec un message, le reste s'exécute. Elle ne sert pas à
vérifier les valeurs annoncées, seulement à prouver que la chaîne tient debout.

---

## 6. Étape 4 — Comparer les valeurs

Toutes les valeurs ci-dessous se lisent dans `results/metrics.json`, produit par
`make reproduce`. La colonne « clé » donne le chemin exact.

### 6.1 Inventaire — déterministe, aucune tolérance

Ces valeurs ne dépendent ni du matériel ni du modèle : les outils d'inventaire
sont entièrement déterministes. **Tout écart est une anomalie**, pas une variation.

| Grandeur | Clé | Attendu |
|---|---|---|
| Trouvailles, variante A | `resume.si_billing_A.trouvailles` | 57 |
| Composants du CBOM, A | `resume.si_billing_A.cbom_composants` | 57 |
| CBOM valide au schéma 1.6, A | `resume.si_billing_A.cbom_valide` | `true` |
| Rappel global, A | `resume.si_billing_A.rappel_pct` | 100,0 |
| Rappel sur actifs cachés, A | `resume.si_billing_A.rappel_caches_pct` | 100,0 |
| Précision, A | `resume.si_billing_A.precision_pct` | 94,7 |
| Trouvailles, variante B | `resume.si_payroll_B.trouvailles` | 38 |
| Composants du CBOM, B | `resume.si_payroll_B.cbom_composants` | 38 |
| CBOM valide au schéma 1.6, B | `resume.si_payroll_B.cbom_valide` | `true` |
| Rappel global, B | `resume.si_payroll_B.rappel_pct` | 52,9 |
| Rappel sur actifs cachés, B | `resume.si_payroll_B.rappel_caches_pct` | 40,0 |
| Précision, B | `resume.si_payroll_B.precision_pct` | 97,4 |

> **La variante B n'a pas été vue pendant le développement.** Ses 52,9 % de rappel
> sont le résultat honnête d'un inventaire confronté à un système inconnu, et non
> un échec de reproduction. La typologie des actifs manqués figure au §9 et dans
> le rapport technique.

**Rappel et précision par type d'actif.** Le sujet exige ces deux taux « global
et par type d'actif ». Ils sont publiés sous
`resultats.<variante>.evaluation.par_type`, chaque entrée portant les effectifs
qui les produisent — `actifs_plantes`, `detectes`, `trouvailles`,
`trouvailles_correctes` — de sorte que chaque pourcentage se recalcule à la main.

| Type d'actif | Rappel A | Rappel B | Précision B |
|---|---|---|---|
| `certificate` | 100,0 (10/10) | 100,0 (7/7) | 100,0 |
| `related-crypto-material` | 100,0 (11/11) | 68,8 (11/16) | 91,7 |
| `protocol` | 100,0 (7/7) | 54,5 (6/11) | 100,0 |
| `algorithm` | 100,0 (26/26) | 36,1 (13/36) | 100,0 |

Contrôle d'intégrité que l'auditeur peut exécuter : la somme des
`actifs_plantes` doit valoir `total_verite`, et celle des `trouvailles` doit
valoir `total_findings`. La ventilation complète des faux négatifs, par
visibilité, par mécanisme de masquage, par type et par famille de ressource,
s'obtient par :

```bash
python3 - <<'PY'
import json, collections
ev = json.load(open("results/raw/si_payroll_B.json"))["evaluation"]
for cle in ("visibilite", "masquage", "type"):
    print(cle, dict(collections.Counter(
        (f.get(cle) or "(aucun)") for f in ev["faux_negatifs"])))
PY
```

Les PKI sont régénérées à chaque exécution et ne sont donc **pas** identiques
octet à octet d'une machine à l'autre (générateur aléatoire du système). C'est
l'inventaire produit qui est identique, et c'est lui qui est mesuré.

### 6.2 Tailles cryptographiques — déterministes

Clés sous `resultats.bench_pqc.agrege.tailles_octets`, en octets, encodage DER.

| Algorithme | Signature | Clé publique | Certificat |
|---|---|---|---|
| ML-DSA-65 | 3 309 | 1 974 | 5 520 |
| SLH-DSA-SHA2-192f | 35 664 | 66 | 35 967 |
| SLH-DSA-SHA2-192s | 16 224 | 66 | 16 527 |
| ECDSA P-256 | **70 ou 71** | 91 | 396 |
| RSA-2048 | 256 | 294 | 791 |

Seule exception : la signature **ECDSA P-256** varie de 70 à 72 octets selon
l'encodage DER des entiers `r` et `s`. Mesurée à 71,0 ± 1,0 sur trois répétitions.

**Échange de clés**, clés sous `…tailles_octets.kem_pubkey` et `…kem_chiffre` :

| Grandeur | ML-KEM-768 | X25519 | Rapport |
|---|---|---|---|
| Clé publique | 1 206 o | 44 o | ×27,4 |
| Chiffré d'encapsulation | **1 088 o** | — | ×24,7 |

Les 1 088 octets sont exactement la taille de chiffré que FIPS 203 fixe pour
ML-KEM-768 : la mesure retrouve la norme, ce qui vaut contrôle de la chaîne de
mesure elle-même. X25519 n'a pas de chiffré — ce n'est pas un mécanisme
d'encapsulation mais un échange Diffie-Hellman, où le pair renvoie une clé
publique éphémère de 44 octets. C'est cette clé qui sert de référence au rapport
de la dernière ligne, les deux objets jouant le même rôle dans l'échange.

Chaîne de certificats ML-DSA, clés sous `…agrege.chaine_octets` : racine 5 540 o,
intermédiaire 5 551 o, feuille 5 593 o, message `Certificate` **11 144 o** — soit
le double d'un certificat auto-signé unique.

### 6.3 Temps et débits — dépendants de la machine

Mesurés sur trois répétitions de dix secondes par configuration. **Tolérance :
deux écarts-types** autour de la moyenne, soit environ 95 % des exécutions si la
dispersion est normale.

Protocole : `-n 3 -d 20`, soit trois répétitions de vingt secondes par
configuration. La fenêtre a été portée de dix à vingt secondes le 7 décembre,
après qu'une campagne à dix secondes eut donné jusqu'à 96 % d'amplitude sur le
surcoût de débit. Allonger la fenêtre de mesure réduit la dispersion ; multiplier
les répétitions courtes ne l'aurait pas fait.

| Grandeur | Clé (`resultats.bench_pqc.agrege.`…) | Moyenne | Tolérance (2σ) |
|---|---|---|---|
| Surcoût de taille ML-DSA-65 / ECDSA | `surcouts.signature_mldsa65_vs_ecdsa_p256` | ×46,6 | ± 1,3 |
| Temps de signature SLH-DSA-192f / ML-DSA | `surcouts.sign_temps_slhdsa192f_vs_mldsa65` | ×5,8 | ± 0,5 |
| Temps de signature SLH-DSA-192s / ML-DSA | `surcouts.sign_temps_slhdsa192s_vs_mldsa65` | ×119,1 | ± 27,1 |
| Débit de poignée de main, tout post-quantique | `surcouts.handshake_debit_tout_pqc_vs_classique_pct` | −20,8 % | ± 6,7 |
| Poignées/s, ECDSA + X25519 | `handshake_cps.ECDSA-P256_X25519` | 2 312,0 | ± 185,2 |
| Poignées/s, ML-DSA-65 + X25519MLKEM768 | `handshake_cps.ML-DSA-65_X25519MLKEM768` | 1 828,3 | ± 44,1 |
| Signature ML-DSA-65 | `temps_op_us.ML-DSA-65.sign` | 4 505 µs | ± 665 |
| Signature SLH-DSA-192s | `temps_op_us.SLH-DSA-192s.sign` | 533 740 µs | ± 56 209 |

**Latence de poignée de main**, clé `…agrege.handshake_latence_ms`. Grandeur
**dérivée** du débit et non mesurée séparément : `s_time` enchaîne les connexions
l'une après l'autre, donc mille divisé par le débit donne le temps moyen d'une
poignée de main. Elle est publiée parce que le sujet la demande, et signalée
comme dérivée pour qu'elle ne soit pas prise pour une mesure indépendante.

| Signature et groupe | Poignées/s | Latence (ms) |
|---|---|---|
| RSA-2048 + X25519 | 2 579,3 ± 47,7 | 0,388 ± 0,007 |
| ECDSA-P256 + X25519 *(tout classique)* | 2 312,0 ± 92,6 | 0,433 ± 0,018 |
| ECDSA-P256 + X25519MLKEM768 *(hybride)* | 2 066,2 ± 76,4 | 0,484 ± 0,017 |
| ML-DSA-65 + X25519 | 1 944,2 ± 43,2 | 0,515 ± 0,011 |
| ML-DSA-65 + X25519MLKEM768 *(tout post-quantique)* | 1 828,3 ± 22,0 | 0,547 ± 0,007 |

La comparaison demandée par le sujet — classique, hybride, ML-DSA — se lit sur
ces cinq lignes. L'essentiel du surcoût vient de la **signature** : passer de
X25519 à l'hybride coûte 10,6 % de débit à signature constante, tandis que passer
d'ECDSA à ML-DSA en coûte 15,9 % à groupe constant.

**Avertissement sur les temps de vérification.** Les mesures `verify` restent les
plus dispersées du jeu : `SLH-DSA-192f.verify` à 4 760 ± 733 µs, soit 15 %
d'écart-type relatif. La cause est connue et assumée : `mesurer.sh` effectue trop
peu d'itérations pour cette opération, la plus rapide des trois. Leur tolérance
doit être lue à **deux écarts-types au moins**, et ces valeurs ne sont pas citées
comme résultats principaux.

### 6.4 Apport des agents — dépendant du modèle

Campagne du 7 décembre 2026, quatre configurations × trois répétitions,
**douze exécutions, aucun échec**. Clés sous
`resultats.ablation.configurations.<clé>.agrege`.

| Configuration | Clé | Score du plan | Tolérance (2σ) | Durée moyenne | Échecs |
|---|---|---|---|---|---|
| (b) `qwen3:4b` — **le produit** | `b_8go` | 98,1 | ± 0,0 | 1 378,9 s | 0 |
| (c) `qwen3:8b` | `c_16go` | 96,3 | ± 0,5 | 626,6 s | 0 |
| (d) `qwen3:0.6b` | `d_tres_petit` | 72,6 | ± 0,0 | 117,5 s | 0 |
| (a) sans modèle de langage | `a_sans_llm` | 71,4 | ± 0,0 | 0,87 s | 0 |

**L'apport mesuré des agents est de 26,7 points** — l'écart entre (b) et (a).
Il porte **entièrement sur le sourcing** : la référence déterministe obtient
1,00 sur les cinq critères qu'une règle fixe peut satisfaire, et **0,00 sur les
deux critères de citation**, qu'aucune des trois configurations avec modèle ne
manque.

Trois réserves que l'auditeur doit connaître pour lire ce tableau.

L'apport est celui du **couple RAG–modèle**, non du modèle : `qwen3:0.6b`
remporte lui aussi les deux critères de sourcing. Ce que les modèles plus grands
apportent, c'est de nommer les actifs et d'enchaîner les vagues.

La **couverture des actifs favorise structurellement la référence** (1,00 contre
0,87 pour la meilleure configuration avec modèle) : l'heuristique répartit tous
les actifs sans en choisir aucun, là où un modèle sélectionne.

La **taille ne prédit pas la qualité** : (b) devance (c) de 1,8 point en mettant
deux fois plus de temps. C'est ce résultat, et non un contournement, qui fait de
`qwen3:4b` le modèle du produit.

Conditions expérimentales déclarées, identiques pour les quatre configurations et
figées dans `config/experiment.yaml` : température 0, graine 42, fenêtre de
contexte 8 192 jetons, **mode raisonnement désactivé** (`raisonnement: false`).

La désactivation du raisonnement n'est pas un détail d'optimisation : avec le
raisonnement actif, la génération du plan par `qwen3:4b` dépassait la borne
d'alors — 1 200 s — et se repliait sur un plan vide. Cette borne a depuis été
relevée à **1 800 s** (`TIMEOUT_LLM` dans `src/pqc_copilot/agents/base.py`),
deux agents sur cinq s'étant révélés collés au plafond précédent. L'effet mesuré
est consigné dans `src/pqc_copilot/prompts/CHANGELOG.md`.

---

## 7. Étape 5 — Rejouer l'étude d'ablation

```bash
make ablation
```

**Quatre** configurations × trois répétitions. Le sujet en exige trois au
minimum ; la quatrième est la référence déterministe, sans modèle de langage,
sans laquelle l'apport des agents ne se mesure contre rien.

| | Valeur annoncée |
|---|---|
| Durée | **1 h 47** (`duree_campagne_s` = 6 425,4), dont 1 h 09 pour les seules trois répétitions de `qwen3:4b` |
| Résultats bruts | `results/raw/ablation.json`, écrit après **chaque** configuration |
| Traces par exécution | `traces/ablation/<config>_rep<n>.jsonl` |

La campagne est **reprenable** : une répétition dont le fichier de résultat existe
déjà est reprise au lieu d'être rejouée. Pour tout refaire de zéro, supprimer
`results/ablation/` et `traces/ablation/`, ou passer `--refaire`.

Une exécution qui se replie sur un plan vide est comptée comme **échec** et
**exclue des moyennes**. Les clés `executions`, `retenues` et `echecs` de chaque
configuration permettent de le vérifier.

---

## 8. Étape 6 — Vérifications complémentaires de l'annexe B

### 8.1 Rejouer une exécution unitaire et lire ses traces

```bash
uv run python scripts/run_audit.py --help
uv run python scripts/run_audit.py --auto --si data/si_billing_A \
    --sortie /tmp/audit.json --traces /tmp/audit.jsonl
uv run python scripts/run_audit.py --afficher-traces /tmp/audit.jsonl
```

La dernière commande rejoue le journal JSONL en clair : chaque message d'agent,
chaque appel d'outil avec ses arguments et son résultat.

### 8.2 Aucun secret publié

```bash
gitleaks detect --source . --no-banner
```

Attendu : aucune fuite. Cette vérification est également exécutée en intégration
continue sur **l'historique complet**, à chaque poussée et sur le tag `v1.0.0`.

Aucune clé privée n'est versionnée : les PKI des systèmes fictifs et du
démonstrateur sont régénérées localement et exclues par `.gitignore`.

### 8.3 Les agents n'invoquent que leurs outils autorisés

Chaque agent porte une liste fermée. Pour la vérifier sur un échantillon de
traces :

```bash
python3 -c "
import json, collections, sys
par_agent = collections.defaultdict(set)
for ligne in open(sys.argv[1], encoding='utf-8'):
    e = json.loads(ligne)
    if e.get('type') == 'appel_outil':
        par_agent[e['agent']].add(e['outil'])
for agent, outils in sorted(par_agent.items()):
    print(f'{agent:<16} {sorted(outils)}')
" traces/audit.jsonl
```

Listes attendues :

| Agent | Outils autorisés |
|---|---|
| Inventoriste | `analyser_x509`, `scan_ssh`, `scan_tls_lab`, `semgrep_crypto`, `detecter_cles_reutilisees` |
| Cartographe | `construire_cbom`, `valider_schema` |
| Analyste | `score_mosca` |
| Architecte | `rechercher_standard` |
| Démonstrateur | `bench_pqc` |

Un appel hors liste est refusé par le code et journalisé avec la mention
`hors liste fermee` ; aucune trace publiée n'en contient.

### 8.4 Intégration continue sur le tag

L'adresse de l'exécution déclenchée par le tag `v1.0.0` figure sur la fiche de
dépôt : elle n'existe qu'une fois le tag poussé, donc après la constitution de
cette archive. Elle se retrouve aussi par
`gh run list --workflow=ci.yml --branch=v1.0.0`, ou dans l'onglet *Actions* du
dépôt, filtré sur le tag.

Trois travaux : tests et couverture (seuil 70 % verrouillé), `gitleaks` sur
l'historique complet, évaluation réduite avec publication des métriques en
artefact.

---

## 9. Limites connues et écarts assumés

Ces points sont déclarés ici plutôt que découverts par l'auditeur. Le sujet
demande que les résultats négatifs soient publiés au même titre que les succès.

**Rappel de 52,9 % sur la variante non vue.** L'inventaire est *précis mais pas
exhaustif* — 97,4 % de précision pour 52,9 % de rappel. C'est le mode de
défaillance le plus dangereux, puisqu'il produit un CBOM d'apparence propre sur un
périmètre amputé. Le détail par type, publié au §6.1, montre que ce taux global
recouvre deux régimes opposés : **100 % de rappel sur les certificats**, décodés
par leur structure, contre **36,1 % sur les algorithmes**, reconnus par leur nom.

**Les actifs manqués ne sont pas les actifs cachés.** Vingt-quatre des
trente-trois faux négatifs de la variante B étaient déclarés *visibles* ; neuf
seulement relevaient d'un mécanisme de masquage. L'outil ne bute pas sur les
pièges tendus, il bute sur des primitives absentes de son catalogue.

**Lecture des listes dans les analyseurs de configuration.** Face à
`ssl_ciphers A:B:C` ou `KexAlgorithms x,y,z`, `scan_tls_lab` et `scan_ssh` ne
retiennent que la première valeur. **Sept** actifs de la variante B sont manqués
pour cette seule raison, et ils sont vérifiables un par un :

| Directive | Fichier | Actifs manqués |
|---|---|---|
| `ssl_ciphers ECDHE-ECDSA…:ECDHE-RSA…:DHE-RSA…` | `nginx/snippets/ssl-commun.conf` | PAY-29, PAY-30 |
| `ssl_ciphers RC4-SHA:AES128-SHA:DES-CBC3-SHA:…` | `nginx/conf.d/sirh-legacy.conf` | PAY-39, PAY-40 |
| `KexAlgorithms sntrup761…,curve25519-sha256,diffie-hellman-group16-sha512` | `ssh/sshd_config` | PAY-44, PAY-45 |
| `Ciphers chacha20-poly1305…,aes256-gcm…` | `ssh/sshd_config` | PAY-47 |

Dans chaque cas, la première valeur est inventoriée et les suivantes ignorées.
Le défaut est identifié, chiffré, et **délibérément non corrigé** : la correction
imposerait de réécrire la vérité terrain de la variante A et de republier sa
précision de référence, à quelques heures du dépôt.

**Dispersion des temps de vérification** — voir §6.3.

**`bench_pqc` écrit `results/metrics.json`.** L'outil du Démonstrateur écrit dans
le fichier que `agreger_metrics.py` est censé posséder. Dans `make reproduce`
l'ordre des cibles protège le résultat — l'agrégation vient après l'audit — mais
un `make audit` lancé isolément écrase l'agrégat. Régénérer alors par
`make metrics`.

**Image Docker non épinglée.** Le `Dockerfile` du démonstrateur part de
`debian:trixie-slim` sans empreinte figée ; une reconstruction ultérieure peut
donc embarquer une version différente d'OpenSSL 3.5.

**Démonstration SSH dépendante de l'hôte.** `demo_ssh.sh` utilise l'OpenSSH de la
machine, pas celui du conteneur. Sur une distribution antérieure à OpenSSH 9.9,
la démonstration est sautée avec un message.

**Installation d'Ollama sans vérification d'empreinte.** Le script officiel
d'installation ne vérifie pas la somme de contrôle du binaire téléchargé ; la
confiance repose sur HTTPS seul.

---

## 10. Conclusion attendue

| Constat | Conclusion |
|---|---|
| Valeurs déterministes identiques, valeurs mesurées dans les tolérances | **reproductible** |
| Valeurs déterministes identiques, une mesure hors tolérance | **partiellement reproductible** — consigner laquelle et l'écart |
| Une valeur déterministe différente | **non reproductible** — il s'agit d'une anomalie, non d'une variation |

Une valeur déterministe qui diffère mérite un signalement : elle signifie qu'un
outil ne se comporte pas de la même façon sur la machine de l'auditeur, et c'est
un résultat en soi.
