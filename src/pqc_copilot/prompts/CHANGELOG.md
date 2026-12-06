# Journal des prompts systeme

Chaque agent charge son prompt systeme depuis `prompts/<agent>.md` via
`charger_prompt()` (defini dans `agents/base.py`). Les prompts sont versionnes
par git ; ce fichier consigne les changements notables et leur effet mesure sur
les metriques (exigence 6.5 du sujet).

## Historique

### 2026-11-29 — Externalisation des prompts
Les cinq prompts systeme, jusque-la en ligne dans les modules d'agents, sont
deplaces dans `prompts/`. Aucun changement de texte : effet nul sur les metriques
(89 tests inchanges).

### 2026-11-29 — Architecte : remplissage du champ `standard`
Ajout, dans le prompt de l'Architecte, de la consigne de renseigner le champ
structure `standard` de chaque vague (reference normative, format « source p.N »).
Effet mesure : le champ `standard`, auparavant toujours vide, est desormais
rempli — verifie via `scripts/test_architecte.py` (vagues sourcees sur
`ANSSI-avis-migration-2023.pdf p.2` et `ANSSI-FT-11-TLS-1.3.pdf p.9`). Aucune
regression des metriques deterministes.

### 2026-12-06 — Architecte : effort estime et dependances
Le modele `Vague` ne portait ni effort estime ni dependances, alors que le §5.4
du sujet les exige et qu'un diagramme de Gantt genere depuis les donnees ne peut
se passer d'une duree. Les deux champs sont ajoutes au schema avec une valeur par
defaut (`effort_jours = 0`, `dependances = []`), de sorte qu'un modele qui ne les
renseigne pas produise un plan incomplet plutot qu'une erreur de generation. Le
prompt de l'Architecte demande desormais explicitement les deux, en precisant
qu'ils alimentent le diagramme de Gantt.

Effet mesure : consigne par la campagne d'ablation
(`scripts/campagne_ablation.py`), qui note chaque configuration sur les criteres
`effort_renseigne` et `dependances_explicites`. Le taux de remplissage de ces
deux champs selon la taille du modele fait partie des resultats publies : c'est
precisement le genre de capacite ou l'ecart entre un modele de 4 et de 8
milliards de parametres est attendu.
