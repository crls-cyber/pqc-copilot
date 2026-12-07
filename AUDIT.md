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
# DOI : <!-- À COMPLÉTER : 10.5281/zenodo.XXXXXXX -->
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

Empreinte de la clé publique : <!-- À COMPLÉTER : empreinte minisign -->

Si `minisign` n'est pas disponible : `apt install minisign` (Debian ≥ 12) ou
[jedisct1/minisign](https://github.com/jedisct1/minisign). La clé publique est
aussi lisible en clair dans `minisign.pub` ; sa comparaison avec l'empreinte
ci-dessus se fait à l'œil, ce document faisant partie de l'archive signée.

```bash
# 3. L'archive Zenodo correspond bien à cette version
sha256sum pqc-copilot-v1.0.0.zip
```

Attendu : <!-- À COMPLÉTER : SHA-256 de l'archive Zenodo -->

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
| Durée | <!-- À COMPLÉTER : mesurée par `/usr/bin/time -v make reproduce` --> |
| Mémoire de pointe | <!-- À COMPLÉTER --> |
| Matériel de référence | <!-- À COMPLÉTER : voir `results/ENVIRONMENT.json` --> |

Pour mesurer durée et mémoire sur votre machine :

```bash
/usr/bin/time -v make reproduce 2>&1 | tee /tmp/reproduce.log
grep -E 'Elapsed|Maximum resident' /tmp/reproduce.log
```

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
| Trouvailles, variante B | `resume.si_payroll_B.trouvailles` | 35 |
| Composants du CBOM, B | `resume.si_payroll_B.cbom_composants` | 35 |
| CBOM valide au schéma 1.6, B | `resume.si_payroll_B.cbom_valide` | `true` |
| Rappel global, B | `resume.si_payroll_B.rappel_pct` | 48,6 |
| Rappel sur actifs cachés, B | `resume.si_payroll_B.rappel_caches_pct` | 40,0 |
| Précision, B | `resume.si_payroll_B.precision_pct` | 97,1 |

> **La variante B n'a pas été vue pendant le développement.** Ses 48,6 % de rappel
> sont le résultat honnête d'un inventaire confronté à un système inconnu, et non
> un échec de reproduction. La typologie des actifs manqués figure au §9 et dans
> le rapport technique.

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

Seule exception : la signature **ECDSA P-256** varie de 70 à 71 octets selon
l'encodage DER des entiers `r` et `s`. Mesurée à 70,7 ± 0,6 sur trois répétitions.

Échange de clés : ML-KEM-768 → 1 206 o, X25519 → 44 o.

Chaîne de certificats ML-DSA, clés sous `…agrege.chaine_octets` : racine 5 540 o,
intermédiaire 5 551 o, feuille 5 593 o, message `Certificate` **11 144 o** — soit
le double d'un certificat auto-signé unique.

### 6.3 Temps et débits — dépendants de la machine

Mesurés sur trois répétitions de dix secondes par configuration. **Tolérance :
deux écarts-types** autour de la moyenne, soit environ 95 % des exécutions si la
dispersion est normale.

| Grandeur | Clé (`resultats.bench_pqc.agrege.`…) | Moyenne | Tolérance (2σ) |
|---|---|---|---|
| Surcoût de taille ML-DSA-65 / ECDSA | `surcouts.signature_mldsa65_vs_ecdsa_p256` | ×46,8 | ± 0,8 |
| Temps de signature SLH-DSA-192f / ML-DSA | `surcouts.sign_temps_slhdsa192f_vs_mldsa65` | ×6,1 | ± 0,5 |
| Temps de signature SLH-DSA-192s / ML-DSA | `surcouts.sign_temps_slhdsa192s_vs_mldsa65` | ×117,2 | ± 9,8 |
| Débit de poignée de main, tout post-quantique | `surcouts.handshake_debit_tout_pqc_vs_classique_pct` | −23,6 % | ± 3,4 |
| Poignées/s, ECDSA + X25519 | `handshake_cps.ECDSA-P256_X25519` | 2 396,7 | ± 107,8 |
| Poignées/s, ML-DSA-65 + X25519MLKEM768 | `handshake_cps.ML-DSA-65_X25519MLKEM768` | 1 829,9 | ± 41,3 |
| Signature ML-DSA-65 | `temps_op_us.ML-DSA-65.sign` | 4 393 µs | ± 300 |
| Signature SLH-DSA-192s | `temps_op_us.SLH-DSA-192s.sign` | 514 313 µs | ± 7 584 |

**Avertissement sur les temps de vérification.** Les trois mesures `verify`
présentent la plus forte dispersion du jeu : jusqu'à **24,9 % d'amplitude** pour
SLH-DSA-192s (4 241 ± 568 µs). La cause est connue et assumée : `mesurer.sh`
effectue trop peu d'itérations pour cette opération, qui est la plus rapide des
trois. Leur tolérance doit être lue à **deux écarts-types au moins**, et ces
valeurs ne sont pas citées comme résultats principaux.

### 6.4 Apport des agents — dépendant du modèle

<!-- À COMPLÉTER après la campagne d'ablation : tableau des quatre configurations,
     moyenne et écart-type du score de plan, nombre d'exécutions retenues et
     d'échecs, tolérance à deux écarts-types. -->

Conditions expérimentales déclarées, identiques pour les quatre configurations et
figées dans `config/experiment.yaml` : température 0, graine 42, fenêtre de
contexte 8 192 jetons, **mode raisonnement désactivé** (`raisonnement: false`).

La désactivation du raisonnement n'est pas un détail d'optimisation : avec le
raisonnement actif, la génération du plan par `qwen3:4b` dépassait la borne de
1 200 s et se repliait sur un plan vide. L'effet mesuré est consigné dans
`src/pqc_copilot/prompts/CHANGELOG.md`.

---

## 7. Étape 5 — Rejouer l'étude d'ablation

```bash
make ablation
```

Trois configurations × trois répétitions, conformément au seuil minimal du sujet.

| | Valeur annoncée |
|---|---|
| Durée | <!-- À COMPLÉTER --> |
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

<!-- À COMPLÉTER : https://github.com/crls-cyber/pqc-copilot/actions/runs/XXXXX -->

Trois travaux : tests et couverture (seuil 70 % verrouillé), `gitleaks` sur
l'historique complet, évaluation réduite avec publication des métriques en
artefact.

---

## 9. Limites connues et écarts assumés

Ces points sont déclarés ici plutôt que découverts par l'auditeur. Le sujet
demande que les résultats négatifs soient publiés au même titre que les succès.

**Rappel de 48,6 % sur la variante non vue.** L'inventaire est *précis mais pas
exhaustif* — 97,1 % de précision pour 48,6 % de rappel. C'est le mode de
défaillance le plus dangereux, puisqu'il produit un CBOM d'apparence propre sur un
périmètre amputé. Les causes sont établies une par une dans le rapport : catalogue
fermé de primitives, formats de configuration non reconnus, et lecture partielle
des directives à valeurs multiples.

**Lecture des listes dans les analyseurs de configuration.** Face à
`ssl_ciphers A:B:C` ou `KexAlgorithms x,y,z`, `scan_tls_lab` et `scan_ssh` ne
retiennent que la première valeur. Sept actifs de la variante B sont manqués pour
cette seule raison. Le défaut est identifié, chiffré, et **délibérément non
corrigé** : la correction imposerait de réécrire la vérité terrain de la variante
A et de republier sa précision de référence.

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
