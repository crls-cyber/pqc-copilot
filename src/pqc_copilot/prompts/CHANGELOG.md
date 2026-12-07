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

> **Note du 2026-12-07.** Cette attente etait fausse, et l'entree suivante dit
> pourquoi : les deux champs restaient vides non par incapacite des modeles,
> mais parce que le schema les declarait facultatifs.

### 2026-12-06/07 — Architecte : refonte du prompt et des champs requis

**Constat.** La campagne d'ablation du 6 decembre donnait un resultat absurde :
les deux configurations avec modele perdaient exactement deux criteres sur sept,
toujours les memes — `trois_vagues` et `couverture_p0_p1` — et `qwen3:8b`
echouait trois fois sur trois en consommant une demi-heure par tentative. Le
plus gros modele faisait le moins bien, ce qui devait alerter plutot que
satisfaire.

**Diagnostic, par un banc d'essai rejouant l'appel reel de l'Architecte.** A
modele, contexte et prompt identiques, la generation LIBRE enumerait les actifs
avec leur chemin exact ; la generation CONTRAINTE par le schema ne les ecrivait
pas. `actifs` et `effort_jours` portaient une valeur par defaut : ils etaient
donc facultatifs dans le schema JSON, et un decodage contraint saute ce qui est
facultatif. Le modele ne desobeissait pas — nous lui disions que c'etait
optionnel. Le meme banc a montre la sortie structuree recopiant le resume de
risque entier dans le champ `synthese` avant d'aborder la premiere vague, puis
produisant six vagues : d'ou les 4 424 jetons emis sans jamais refermer le JSON.

**Modifications, indissociables.**

*Prompt* : trois vagues demandees explicitement — le sujet les exige, la grille
les note, le prompt ne les demandait nulle part ; une consigne dediee par champ,
chacune avec un EXEMPLE DE FORMAT, le seul champ que les deux modeles
remplissaient correctement etant le seul qui en avait un ; `synthese` bornee a
deux phrases, avec interdiction de recopier le contexte.

*Schema* : `actifs`, `effort_jours` et `dependances` deviennent requis ;
`vagues` devient requise avec au moins un element. Ce que la grille note, le
schema doit l'exiger. La seconde correction a ete necessaire parce que la
premiere, seule, avait ouvert une autre porte : rendre chaque vague plus
couteuse tout en laissant legal de n'en produire AUCUNE. `qwen3:4b` a pris cette
sortie trois fois sur trois, emettant une synthese et zero vague sans la moindre
erreur.

**Effet mesure.** Les quatre configurations ont ete remesurees ensemble, sur la
meme grille, inchangee.

| Configuration | Avant | Apres |
|---|---|---|
| (a) aucun modele | 71,4 % | 71,4 % |
| (b) `qwen3:4b` | 42,9 % | **98,1 %** |
| (c) `qwen3:8b` | echec x3 | **96,3 %** |
| (d) `qwen3:0.6b` | 57,1 % | **72,6 %** |

La reference deterministe est **inchangee**, ce qui etablit que la grille n'a pas
ete rendue plus clemente : elle note exactement comme avant. Ce qui a change,
c'est ce que nous demandions.

**Ce qui n'a PAS ete modifie.** Aucun parametre d'echantillonnage : temperature
0, graine 42 et fenetre de contexte 8 192 sont ceux du 5 decembre. La
documentation de Qwen deconseille pourtant le decodage glouton, et un profil de
sampling alternatif avait ete essaye au banc — il n'a pas ete retenu, la
correction du prompt et du schema ayant suffi. Une borne `num_predict` a
toutefois ete declaree, pour qu'une generation qui ne se termine pas echoue
avant la borne de temps plutot que de la consommer entierement.
