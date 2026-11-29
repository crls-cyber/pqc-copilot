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
