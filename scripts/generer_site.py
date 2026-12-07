#!/usr/bin/env python3
"""Génère le site public : page de résultats, tableau de bord et Gantt.

Trois exigences du sujet sont couvertes par ce script :
  §6.7 — page de résultats publique, générée automatiquement à partir de
         results/metrics.json et publiée sur GitHub Pages ;
  §5.5 — tableau de bord HTML de la migration, généré à partir du CBOM ;
  §5.4 — feuille de route en trois vagues présentée en diagramme de Gantt
         généré depuis les données.

Les pages sont **autonomes** : aucun script, aucune ressource distante, aucun
réseau à l'affichage. Les graphiques sont du SVG écrit ici même. Chaque
graphique est accompagné d'étiquettes directes et d'un tableau de valeurs, afin
que l'information ne repose jamais sur la seule couleur.

Usage :
    uv run python scripts/generer_site.py
    uv run python scripts/generer_site.py --sortie docs
"""
from __future__ import annotations

import argparse
import html
import json
from datetime import datetime, timezone
from pathlib import Path

# --- Palette : instance de référence du référentiel de visualisation -------
# Catégorielle (4 premiers créneaux) et palette d'état, validées par
# scripts/validate_palette.js : bandes de clarté, plancher de chroma,
# séparation pour les déficiences de vision des couleurs et plancher en vision
# normale. L'avertissement de contraste impose étiquettes visibles et tableau.
SERIE_CLAIR = ["#257de0", "#f47230", "#00b894", "#f2a600"]
SERIE_SOMBRE = ["#338ced", "#e76624", "#00a888", "#d28e05"]
ETAT = {"critical": "#dc3c3d", "serious": "#f18a59",
        "warning": "#fbb315", "good": "#0aac23"}
# Rampe ordinale bleue, du plus urgent au moins urgent. Le pas le plus clair
# retenu est 250 : en mode clair, rien de plus clair ne tient le rapport 2:1.
VAGUE_CLAIR = ["#1b64be", "#338ced", "#84b9f3"]
VAGUE_SOMBRE = ["#84b9f3", "#338ced", "#1757ac"]

# --- Figures publiees comme fichiers autonomes -----------------------------
#
# Le sujet exige des « figures regenerees par script » et l'annexe B prevoit
# `results/figures/`. Les fragments ci-dessous sont incorpores dans le HTML ;
# ils sont EN OUTRE ecrits en fichiers `.svg` autonomes. Deux ajouts sont
# necessaires pour qu'ils s'affichent hors de la page : l'espace de noms XML,
# inutile en HTML mais exige dans un fichier, et une feuille de style minimale,
# les fragments s'appuyant sur les classes et les variables de la page.

FIGURES: list[tuple[str, str]] = []


def retenir(nom: str, fragment: str) -> str:
    """Conserve une figure en vue de son ecriture, et la renvoie inchangee."""
    if fragment.lstrip().startswith("<svg"):
        FIGURES.append((nom, fragment))
    return fragment


def _couleurs_litterales() -> dict[str, str]:
    """Correspondance nom de variable CSS -> couleur litterale."""
    s, v = SERIE_CLAIR, VAGUE_CLAIR
    c = {f"serie-{i + 1}": s[i] for i in range(4)}
    c.update({f"vague-{i + 1}": v[i] for i in range(3)})
    c.update(ETAT)
    c.update({"texte": "#191919", "texte-doux": "#666666", "bord": "#e4e4e4"})
    return c


def style_figure() -> str:
    """Feuille de style minimale d'une figure autonome.

    Les couleurs y sont ecrites EN TOUTES LETTRES, et non en variables CSS.
    Un navigateur resout `var(--vague-1)` ; rsvg-convert, Word et la plupart
    des moteurs d'impression ne le font pas, et retombent sur du noir. Une
    figure publiee doit garder ses couleurs partout, pas seulement dans un
    navigateur. Les valeurs restent lues dans les constantes du module, de
    sorte qu'une figure autonome ne puisse pas diverger de son equivalent
    incorpore. Le mode sombre est volontairement omis : un fichier publie
    s'affiche de la meme facon pour tout le monde.
    """
    c = _couleurs_litterales()
    return (
        "<style>\n"
        f"svg{{background:#ffffff;"
        "font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;}\n"
        f".graphe .lib{{font-size:13px;fill:{c['texte']};}}\n"
        f".graphe .val{{font-size:13px;font-weight:600;fill:{c['texte']};"
        "dominant-baseline:middle;}\n"
        ".graphe .dans{font-size:12px;fill:#ffffff;dominant-baseline:middle;}\n"
        ".graphe .dans-sombre{font-size:12px;fill:#0e3d7e;dominant-baseline:middle;}\n"
        f".graphe .axe{{font-size:11px;fill:{c['texte-doux']};}}\n"
        f".graphe .grille{{stroke:{c['bord']};stroke-width:1;}}\n"
        "</style>"
    )


def figure_autonome(fragment: str) -> str:
    """Rend un fragment SVG affichable seul : espace de noms, styles, couleurs.

    Les `var(--nom)` du fragment sont remplaces par leur valeur litterale : ils
    ne sont resolus que par un navigateur, et une figure exportee doit garder
    ses couleurs dans un PDF, un document Word ou une impression.
    """
    svg = fragment.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    for nom, valeur in _couleurs_litterales().items():
        svg = svg.replace(f"var(--{nom})", valeur)
    fin_balise = svg.index(">") + 1
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            + svg[:fin_balise] + "\n" + style_figure() + svg[fin_balise:] + "\n")


PRIORITES = [
    ("P0", "critical", "À retirer sans délai"),
    ("P1", "serious", "À migrer vers le post-quantique"),
    ("P2", "warning", "À moderniser"),
    ("P3", "good", "Robuste, à surveiller"),
]

TYPES_LISIBLES = {
    "algorithm": "Algorithmes",
    "certificate": "Certificats",
    "protocol": "Protocoles",
    "related-crypto-material": "Matériel associé",
}


# ===========================================================================
# Lecture tolérante des artefacts
# ===========================================================================

def lire_json(chemin: Path):
    try:
        return json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def valeur(x):
    """Un agrégat {moyenne: …} ou un nombre simple -> un nombre."""
    if isinstance(x, dict):
        return x.get("moyenne")
    return x if isinstance(x, (int, float)) else None


def par_priorite(risque) -> dict:
    """Décompte par priorité, sans figer la clé du résumé de score_mosca."""
    if not isinstance(risque, dict):
        return {}
    for cle in ("resume", "synthese", "agrege"):
        bloc = risque.get(cle)
        if isinstance(bloc, dict) and isinstance(bloc.get("par_priorite"), dict):
            return bloc["par_priorite"]
    if isinstance(risque.get("par_priorite"), dict):
        return risque["par_priorite"]
    return {}


def taux_agilite(risque) -> float | None:
    if not isinstance(risque, dict):
        return None
    for bloc in (risque.get("resume"), risque):
        if isinstance(bloc, dict):
            for cle in ("taux_agilite_pct", "agilite_pct"):
                if isinstance(bloc.get(cle), (int, float)):
                    return bloc[cle]
    return None


def trouver_plan(racine: Path):
    """Cherche un plan produit par le copilote, du plus au moins souhaitable.

    Le passage du produit vient d'abord : c'est la configuration documentée par
    config/experiment.yaml, celle que décrivent le rapport et la carte du
    système. Publier à sa place le plan d'une configuration d'ablation ferait
    dire au tableau de bord autre chose que ce que le dossier affirme.

    Les résultats d'ablation ne sont qu'un repli, pour qu'une page reste
    consultable avant tout « make reproduce ». Ils sont découverts par motif et
    non nommés un à un : les noms de fichiers de la campagne sont historiques,
    et un tri alphabétique place de lui-même la configuration (b) avant (c)
    puis (d) — soit du modèle du produit au plus petit.

    La source retenue est annoncée sur la page : un lecteur doit pouvoir
    distinguer le plan du produit d'un plan d'ablation.
    """
    candidats = [racine / "results" / "raw" / "audit.json"]
    candidats += sorted((racine / "results" / "ablation").glob("*_rep*.json"))
    for chemin in candidats:
        brut = lire_json(chemin)
        if not isinstance(brut, dict):
            continue
        etat = brut.get("resultat", brut)
        if not isinstance(etat, dict):
            continue
        plan = etat.get("plan")
        if isinstance(plan, dict) and plan.get("vagues"):
            modele = (brut.get("execution") or {}).get("modele") or "modèle non déclaré"
            nature = ("passage du produit" if chemin.parent.name == "raw"
                      else f"ablation {chemin.stem}")
            return plan, f"plan produit par le copilote ({modele}, {nature})"
    return None, None


def plan_de_repli(racine: Path):
    """À défaut d'un plan d'agent, le plan déterministe, toujours reproductible."""
    try:
        import sys
        sys.path.insert(0, str(racine / "src"))
        from pqc_copilot.cbom import inventorier_si
        from pqc_copilot.score_mosca import score_mosca
        sys.path.insert(0, str(racine / "scripts"))
        from campagne_ablation import plan_heuristique
        findings = inventorier_si(racine / "data" / "si_billing_A")
        plan = plan_heuristique(score_mosca(findings))
        return plan.model_dump(), "plan déterministe de référence (sans modèle de langage)"
    except Exception:
        return None, None


# ===========================================================================
# Graphiques SVG
# ===========================================================================

def e(t) -> str:
    return html.escape(str(t), quote=True)


def barre_arrondie(x, y, largeur, hauteur, rayon=4) -> str:
    """Barre horizontale : extrémité des données arrondie, base carrée."""
    r = max(0, min(rayon, largeur, hauteur / 2))
    if largeur <= 0:
        return ""
    return (f'M{x},{y} H{x + largeur - r} '
            f'A{r},{r} 0 0 1 {x + largeur},{y + r} '
            f'V{y + hauteur - r} '
            f'A{r},{r} 0 0 1 {x + largeur - r},{y + hauteur} '
            f'H{x} Z')


def barres_horizontales(donnees, couleurs_role, titre_axe="actifs") -> str:
    """Barres horizontales à étiquettes directes. donnees : [(libellé, valeur, rôle)]."""
    if not donnees:
        return '<p class="vide">Aucune donnée.</p>'
    hauteur_barre, ecart, marge_haut = 26, 10, 8
    # La colonne de libelles s'adapte au plus long : une etiquette tronquee
    # rend le graphique illisible, et le referentiel impose des etiquettes
    # directes visibles (relief exige par l'avertissement de contraste).
    plus_long = max((len(str(lib)) for lib, _, _ in donnees), default=10)
    largeur_libelle = max(150, min(320, plus_long * 7 + 16))
    largeur_piste = 420
    hauteur = marge_haut + len(donnees) * (hauteur_barre + ecart)
    maxi = max((v for _, v, _ in donnees if isinstance(v, (int, float))), default=0) or 1

    lignes = [f'<svg class="graphe" viewBox="0 0 {largeur_libelle + largeur_piste + 70} {hauteur}" '
              f'role="img" aria-label="{e(titre_axe)}">']
    y = marge_haut
    for libelle, val, role in donnees:
        v = val if isinstance(val, (int, float)) else 0
        largeur = (v / maxi) * largeur_piste
        lignes.append(
            f'<text class="lib" x="{largeur_libelle - 10}" y="{y + hauteur_barre * 0.7}" '
            f'text-anchor="end">{e(libelle)}</text>')
        lignes.append(
            f'<path d="{barre_arrondie(largeur_libelle, y, largeur, hauteur_barre)}" '
            f'fill="var(--{role})"><title>{e(libelle)} : {v}</title></path>')
        lignes.append(
            f'<text class="val" x="{largeur_libelle + largeur + 8}" '
            f'y="{y + hauteur_barre * 0.7}">{v}</text>')
        y += hauteur_barre + ecart
    lignes.append('</svg>')
    return "\n".join(lignes)


def gantt(vagues) -> str:
    """Diagramme de Gantt : les vagues s'enchaînent, largeur = effort estimé.

    L'intitulé de chaque vague est écrit **au-dessus** de sa barre, et non à
    l'intérieur. Une barre étroite — la troisième vague n'occupe que trois
    jours-homme sur vingt — ne peut pas contenir un intitulé de quarante
    caractères ; le placer dessus lui donne toute la largeur de la figure et
    supprime toute troncature. C'est ce qui rend le diagramme lisible imprimé,
    là où une infobulle ne sert à rien.
    """
    utiles = [v for v in vagues if isinstance(v, dict)]
    if not utiles:
        return '<p class="vide">Aucune vague exploitable.</p>'
    efforts = [max(0, int(v.get("effort_jours") or 0)) for v in utiles]
    total = sum(efforts)
    if total <= 0:
        return ('<p class="vide">Aucun effort estimé : le modèle n\'a pas renseigné '
                '<code>effort_jours</code>, et une vague sans durée ne peut être '
                'représentée sur un diagramme de Gantt.</p>')

    largeur_piste = 660          # la piste occupe toute la largeur utile
    marge_gauche = 16
    marge_haut = 34              # place pour la graduation
    h_titre, h_barre, ecart = 17, 26, 20
    pas = h_titre + h_barre + ecart
    hauteur = marge_haut + len(utiles) * pas
    largeur = marge_gauche + largeur_piste + 58   # 58 : la valeur « 12 j »

    lignes = [f'<svg class="graphe" viewBox="0 0 {largeur} {hauteur}" '
              'role="img" aria-label="Feuille de route en trois vagues, '
              'à l\'échelle de l\'effort en jours-homme">']

    # Graduation : jours cumulés, du début à la fin du projet.
    for part in (0, 0.25, 0.5, 0.75, 1.0):
        x = marge_gauche + part * largeur_piste
        lignes.append(f'<line class="grille" x1="{x:.1f}" y1="{marge_haut - 12}" '
                      f'x2="{x:.1f}" y2="{hauteur - 8}"/>')
        lignes.append(f'<text class="axe" x="{x:.1f}" y="{marge_haut - 18}" '
                      f'text-anchor="middle">{round(part * total)} j</text>')

    debut = 0
    for i, (v, eff) in enumerate(zip(utiles, efforts)):
        y = marge_haut + i * pas
        x = marge_gauche + (debut / total) * largeur_piste
        larg = (eff / total) * largeur_piste
        role = f"vague-{min(i + 1, 3)}"
        numero = v.get("numero", i + 1)
        intitule = v.get("intitule") or f"Vague {numero}"
        priorite = v.get("priorite")

        # L'intitule complet, au-dessus de sa barre, et toujours aligne au
        # meme fer a gauche : c'est la barre qui porte le calendrier, pas le
        # texte. L'aligner sur le depart de la barre ferait deborder la
        # derniere vague hors de la figure, pour aucun gain de lecture.
        etiquette = f"Vague {numero} — {intitule}"
        if priorite:
            etiquette += f" ({priorite})"
        lignes.append(
            f'<text class="lib" x="{marge_gauche}" '
            f'y="{y + h_titre - 4}">{e(etiquette)}</text>')

        y_barre = y + h_titre
        if larg > 2:
            lignes.append(
                f'<rect x="{x + 1:.1f}" y="{y_barre}" width="{max(2, larg - 2):.1f}" '
                f'height="{h_barre}" rx="4" fill="var(--{role})">'
                f'<title>{e(intitule)} — {eff} jours-homme</title></rect>')
        lignes.append(
            f'<text class="val" x="{x + larg + 10:.1f}" '
            f'y="{y_barre + h_barre * 0.6:.1f}">{eff} j</text>')
        debut += eff

    lignes.append('</svg>')
    return "\n".join(lignes)


def tableau(entetes, rangees, classe="") -> str:
    th = "".join(f"<th>{e(h)}</th>" for h in entetes)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rangees)
    return f'<table class="{classe}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>'


# ===========================================================================
# Gabarit
# ===========================================================================

STYLE = """
:root {
  color-scheme: light dark;
  --surface: #ffffff; --carte: #fafafa; --bord: #e4e4e4;
  --texte: #191919; --texte-doux: #666666;
  --serie-1: %s; --serie-2: %s; --serie-3: %s; --serie-4: %s;
  --critical: #dc3c3d; --serious: #f18a59; --warning: #fbb315; --good: #0aac23;
  --vague-1: %s; --vague-2: %s; --vague-3: %s;
}
@media (prefers-color-scheme: dark) {
  :root {
    --surface: #191919; --carte: #222222; --bord: #383838;
    --texte: #efefef; --texte-doux: #9c9c9c;
    --serie-1: %s; --serie-2: %s; --serie-3: %s; --serie-4: %s;
    --vague-1: %s; --vague-2: %s; --vague-3: %s;
  }
}
* { box-sizing: border-box; }
body { margin: 0; padding: 2rem 1.25rem 4rem; background: var(--surface); color: var(--texte);
  font: 16px/1.6 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
main { max-width: 56rem; margin: 0 auto; }
h1 { font-size: 1.9rem; margin: 0 0 .3rem; letter-spacing: -.01em; }
h2 { font-size: 1.25rem; margin: 2.6rem 0 .8rem; padding-bottom: .4rem;
  border-bottom: 1px solid var(--bord); }
h3 { font-size: 1rem; margin: 1.6rem 0 .5rem; }
p.chapeau { color: var(--texte-doux); margin: 0 0 1.5rem; }
nav a { color: var(--serie-1); margin-right: 1.2rem; }
a { color: var(--serie-1); }
.cartes { display: flex; flex-wrap: wrap; gap: .75rem; margin: 1rem 0 1.5rem; }
.carte { flex: 1 1 10rem; background: var(--carte); border: 1px solid var(--bord);
  border-radius: 8px; padding: .85rem 1rem; }
.carte .nombre { font-size: 1.8rem; font-weight: 600; letter-spacing: -.02em; }
.carte .quoi { color: var(--texte-doux); font-size: .82rem; }
.graphe { width: 100%%; height: auto; margin: .6rem 0 .2rem; }
.graphe .lib { font-size: 13px; fill: var(--texte); }
.graphe .val { font-size: 13px; font-weight: 600; fill: var(--texte); dominant-baseline: middle; }
.graphe .dans { font-size: 12px; fill: #ffffff; dominant-baseline: middle; }
.graphe .dans-sombre { font-size: 12px; fill: #0e3d7e; dominant-baseline: middle; }
.graphe .axe { font-size: 11px; fill: var(--texte-doux); }
.graphe .grille { stroke: var(--bord); stroke-width: 1; }
table { border-collapse: collapse; width: 100%%; margin: .8rem 0 1.2rem; font-size: .9rem; }
th, td { text-align: left; padding: .45rem .6rem; border-bottom: 1px solid var(--bord); }
th { color: var(--texte-doux); font-weight: 600; }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; }
.pastille { display: inline-block; width: .7rem; height: .7rem; border-radius: 2px;
  margin-right: .45rem; vertical-align: -1px; }
.vide { color: var(--texte-doux); font-style: italic; }
footer { margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--bord);
  color: var(--texte-doux); font-size: .85rem; }
code { background: var(--carte); padding: .1rem .3rem; border-radius: 3px; font-size: .88em; }
""" % (*SERIE_CLAIR, *VAGUE_CLAIR, *SERIE_SOMBRE, *VAGUE_SOMBRE)


def page(titre: str, corps: str, genere_le: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titre)} — pqc-copilot</title>
<style>{STYLE}</style>
</head>
<body>
<main>
<nav><a href="index.html">Page de résultats</a><a href="tableau-de-bord.html">Tableau de bord de migration</a><a href="https://github.com/crls-cyber/pqc-copilot">Dépôt</a></nav>
{corps}
<footer>
Page générée automatiquement par <code>scripts/generer_site.py</code> à partir de
<code>results/metrics.json</code> et du CBOM — {e(genere_le)}.<br>
Projet individuel n° 7 « Quantum-Ready ». Code sous Apache-2.0, documentation et données sous CC BY 4.0.
</footer>
</main>
</body>
</html>
"""


# ===========================================================================
# Pages
# ===========================================================================

def page_resultats(metrics: dict, ablation, genere_le: str) -> str:
    resume = metrics.get("resume", {}) if isinstance(metrics, dict) else {}
    resultats = metrics.get("resultats", {}) if isinstance(metrics, dict) else {}
    env = (metrics or {}).get("environnement") or {}

    c = []
    c.append("<h1>Résultats</h1>")
    c.append('<p class="chapeau">Copilote multi-agents d\'inventaire cryptographique et de '
             'migration post-quantique. Toutes les valeurs de cette page proviennent de '
             '<code>results/metrics.json</code>, régénéré par <code>make reproduce</code>.</p>')

    # Cartes de tête
    a = resume.get("si_billing_A", {})
    b = resume.get("si_payroll_B", {})
    cartes = [
        (f"{a.get('rappel_pct', '—')} %", "Rappel, variante de développement"),
        (f"{b.get('rappel_pct', '—')} %", "Rappel, variante non vue"),
        (f"{b.get('precision_pct', '—')} %", "Précision, variante non vue"),
    ]
    bench = (resultats.get("bench_pqc") or {}).get("agrege") or {}
    surcouts = bench.get("surcouts") or {}
    debit = valeur(surcouts.get("handshake_debit_tout_pqc_vs_classique_pct"))
    if debit is not None:
        cartes.append((f"{debit} %", "Débit de poignée de main, tout post-quantique"))
    c.append('<div class="cartes">' + "".join(
        f'<div class="carte"><div class="nombre">{e(n)}</div>'
        f'<div class="quoi">{e(q)}</div></div>' for n, q in cartes) + "</div>")

    # Inventaire
    c.append("<h2>Inventaire</h2>")
    c.append("<p>La variante A a servi au développement des outils ; la variante B, un système "
             "d'information de paie, n'a jamais été vue pendant leur écriture. L'écart entre "
             "les deux mesure la capacité de l'inventaire à généraliser.</p>")
    rangees = []
    for cle, titre in (("si_billing_A", "A — facturation (développement)"),
                       ("si_payroll_B", "B — paie (non vue)")):
        r = resume.get(cle, {})
        det = resultats.get(cle, {})
        rangees.append([
            e(titre),
            f'<span class="n">{e((det.get("evaluation") or {}).get("total_verite", "—"))}</span>',
            f'<span class="n">{e(r.get("trouvailles", "—"))}</span>',
            f'<span class="n">{e(r.get("rappel_pct", "—"))} %</span>',
            f'<span class="n">{e((det.get("evaluation") or {}).get("rappel_caches_pct", "—"))} %</span>',
            f'<span class="n">{e(r.get("precision_pct", "—"))} %</span>',
            "oui" if r.get("cbom_valide") else "non",
        ])
    c.append(tableau(["Variante", "Actifs plantés", "Trouvailles", "Rappel",
                      "Rappel actifs cachés", "Précision", "CBOM valide"], rangees))

    # Ventilation par type d'actif : le sujet demande ces deux taux « global et
    # par type d'actif ». Les lignes sont groupees par type, les deux variantes
    # l'une sous l'autre, pour que la comparaison saute aux yeux.
    sources = (("si_billing_A", "A — développement"), ("si_payroll_B", "B — non vue"))
    ventilation = {cle: (((resultats.get(cle) or {}).get("evaluation") or {})
                         .get("par_type") or {}) for cle, _ in sources}
    types_vus = sorted({t for pt in ventilation.values() for t in pt})
    if types_vus:
        c.append("<h3>Rappel et précision par type d'actif</h3>")
        c.append("<p>Un taux global agrège des comportements très différents. Le détail par "
                 "type montre où l'inventaire généralise et où il décroche.</p>")
        rangees = []
        for t in types_vus:
            for cle, titre in sources:
                v = ventilation[cle].get(t)
                if not isinstance(v, dict):
                    continue
                rangees.append([
                    e(TYPES_LISIBLES.get(t, t)),
                    e(titre),
                    f'<span class="n">{e(v.get("actifs_plantes", "—"))}</span>',
                    f'<span class="n">{e(v.get("trouvailles", "—"))}</span>',
                    f'<span class="n">{e(v.get("rappel_pct", "—"))} %</span>',
                    f'<span class="n">{e(v.get("precision_pct", "—"))} %</span>',
                ])
        c.append(tableau(["Type d'actif", "Variante", "Actifs plantés",
                          "Trouvailles", "Rappel", "Précision"], rangees))

    # Coût du post-quantique
    c.append("<h2>Coût du post-quantique</h2>")
    tailles = bench.get("tailles_octets") or {}
    sig, cert, kem = (tailles.get("signature") or {}, tailles.get("certificat") or {},
                      tailles.get("kem_pubkey") or {})
    chiffre = tailles.get("kem_chiffre") or {}
    rangees = []
    for lib, cl, pq, ratio in (
        ("Signature", sig.get("ECDSA-P256"), sig.get("ML-DSA-65"),
         surcouts.get("signature_mldsa65_vs_ecdsa_p256")),
        ("Certificat", cert.get("ECDSA-P256"), cert.get("ML-DSA-65"),
         surcouts.get("certificat_mldsa65_vs_ecdsa_p256")),
        ("Clé d'échange", kem.get("X25519"), kem.get("ML-KEM-768"),
         surcouts.get("kem_mlkem768_vs_x25519")),
        ("Chiffré d'encapsulation", kem.get("X25519"), chiffre.get("ML-KEM-768"),
         surcouts.get("kem_chiffre_mlkem768_vs_x25519")),
    ):
        r = valeur(ratio)
        rangees.append([e(lib),
                        f'<span class="n">{e(valeur(cl) or "—")} o</span>',
                        f'<span class="n">{e(valeur(pq) or "—")} o</span>',
                        f'<span class="n">×{e(r) if r is not None else "—"}</span>'])
    c.append(tableau(["Grandeur", "Classique", "Post-quantique", "Rapport"], rangees))
    if chiffre:
        c.append("<p>X25519 n'est pas un mécanisme d'encapsulation mais un échange "
                 "Diffie-Hellman : son équivalent du chiffré est la clé publique éphémère "
                 "que renvoie le pair, d'où la même valeur de référence sur les deux "
                 "dernières lignes.</p>")

    # Latence et débit, côte à côte. La latence est dérivée, et c'est dit.
    cps, lat = bench.get("handshake_cps") or {}, bench.get("handshake_latence_ms") or {}
    if lat:
        c.append("<h3>Latence et débit de poignée de main</h3>")
        c.append("<p>La latence est <strong>dérivée</strong> du débit et non mesurée "
                 "séparément : <code>s_time</code> enchaîne les connexions l'une après "
                 "l'autre, donc l'inverse du débit donne le temps moyen d'une poignée de "
                 "main. Les trois comparaisons demandées — classique, hybride et ML-DSA — "
                 "figurent dans ce tableau.</p>")
        c.append(tableau(
            ["Signature et groupe", "Poignées/s", "Latence (ms)"],
            [[e(k.replace("_", " + ")),
              f'<span class="n">{e(valeur(cps.get(k)) if valeur(cps.get(k)) is not None else "—")}</span>',
              f'<span class="n">{e(valeur(lat.get(k)) if valeur(lat.get(k)) is not None else "—")}</span>']
             for k in sorted(lat)]))

    if isinstance(surcouts.get("handshake_debit_tout_pqc_vs_classique_pct"), dict):
        d = surcouts["handshake_debit_tout_pqc_vs_classique_pct"]
        c.append(f'<p>Débit de poignée de main, tout post-quantique contre tout classique : '
                 f'<strong>{e(d.get("moyenne"))} %</strong> (écart type {e(d.get("ecart_type"))}, '
                 f'{e(d.get("n"))} répétitions). Le surcoût en temps vient surtout de la '
                 f'signature, non de l\'échange de clés.</p>')

    # Ablation
    c.append("<h2>Étude d'ablation</h2>")
    if isinstance(ablation, dict) and ablation.get("configurations"):
        c.append("<p>Les quatre configurations produisent le même artefact — un plan de migration "
                 "en vagues — et sont notées par la même grille, dont les critères sont tirés "
                 "des termes du sujet. La configuration sans modèle de langage sert de "
                 "référence déterministe : c'est l'écart avec elle qui mesure l'apport des "
                 "agents.</p>")
        rangees = []
        for cle, r in ablation["configurations"].items():
            ag = r.get("agrege", {})
            d, s = ag.get("duree_s") or {}, ag.get("score_plan_pct") or {}
            rangees.append([
                e(r.get("libelle", cle)),
                f'<span class="n">{e(d.get("moyenne", "—"))}</span>',
                f'<span class="n">{e(s.get("moyenne", "—"))} %</span>',
                f'<span class="n">± {e(s.get("ecart_type", "—"))}</span>',
                f'<span class="n">{e(ag.get("echecs", "—"))}</span>',
            ])
        c.append(tableau(["Configuration", "Durée moyenne (s)", "Note du plan",
                          "Écart type", "Échecs"], rangees))
        criteres = ablation.get("criteres", {})
        if criteres:
            c.append("<h3>Critères de la grille</h3>")
            c.append(tableau(["Critère", "Ce qu'il vérifie"],
                             [[f"<code>{e(k)}</code>", e(v)] for k, v in criteres.items()]))
    else:
        c.append('<p class="vide">Campagne en cours : les résultats seront publiés ici dès '
                 'que <code>results/raw/ablation.json</code> sera disponible.</p>')

    # Environnement
    c.append("<h2>Environnement de mesure</h2>")
    sys_, mat, out = env.get("systeme") or {}, env.get("materiel") or {}, env.get("outils") or {}
    c.append(tableau(["Élément", "Valeur"], [
        ["Distribution", e(sys_.get("distribution", "—"))],
        ["Processeurs logiques", e(mat.get("processeurs_logiques", "—"))],
        ["Mémoire", f'{e(mat.get("memoire_totale_go", "—"))} Go'],
        ["Python", e(out.get("python", "—"))],
        ["OpenSSL", e(out.get("openssl", "—"))],
        ["Commit", f'<code>{e((env.get("depot") or {}).get("commit", "—"))}</code>'],
    ]))
    return page("Résultats", "\n".join(c), genere_le)


def page_tableau_de_bord(cbom, detail_si, plan, origine_plan, genere_le: str) -> str:
    c = ["<h1>Tableau de bord de la migration</h1>"]
    c.append('<p class="chapeau">Construit à partir du CBOM CycloneDX 1.6 du système '
             'd\'information et de l\'analyse de risque quantique. La couleur ne porte jamais '
             'seule l\'information : chaque graphique est doublé d\'un tableau.</p>')

    composants = (cbom or {}).get("components") or []
    risque = (detail_si or {}).get("risque")
    compte_priorite = par_priorite(risque)
    total = len(composants)

    cartes = [(str(total), "Actifs cryptographiques inventoriés")]
    urgents = sum(int(compte_priorite.get(p, 0) or 0) for p in ("P0", "P1"))
    if compte_priorite:
        cartes.append((str(urgents), "Actifs P0 et P1, à traiter en priorité"))
    ag = taux_agilite(risque)
    if ag is not None:
        cartes.append((f"{ag} %", "Taux de crypto-agilité"))
    c.append('<div class="cartes">' + "".join(
        f'<div class="carte"><div class="nombre">{e(n)}</div>'
        f'<div class="quoi">{e(q)}</div></div>' for n, q in cartes) + "</div>")

    # Répartition par type
    c.append("<h2>Répartition par type d'actif</h2>")
    par_type: dict[str, int] = {}
    for comp in composants:
        t = ((comp.get("cryptoProperties") or {}).get("assetType")) or "inconnu"
        par_type[t] = par_type.get(t, 0) + 1
    donnees = [(TYPES_LISIBLES.get(t, t), n, f"serie-{i + 1}")
               for i, (t, n) in enumerate(sorted(par_type.items(), key=lambda x: -x[1]))]
    c.append(retenir("actifs-par-type.svg",
                     barres_horizontales(donnees, SERIE_CLAIR, "Actifs par type")))
    c.append(tableau(["Type", "Actifs", "Part"],
                     [[e(lib), f'<span class="n">{n}</span>',
                       f'<span class="n">{round(100 * n / total)} %</span>' if total else "—"]
                      for lib, n, _ in donnees]))

    # Répartition par priorité
    c.append("<h2>Priorité de migration</h2>")
    if compte_priorite:
        c.append("<p>Priorités issues de l'inégalité de Mosca : durée de confidentialité des "
                 "données, durée de migration et horizon de la menace.</p>")
        donnees = [(f"{p} — {libelle}", int(compte_priorite.get(p, 0) or 0), role)
                   for p, role, libelle in PRIORITES]
        c.append(retenir("actifs-par-priorite.svg",
                         barres_horizontales(donnees, list(ETAT.values()),
                                             "Actifs par priorité")))
        c.append(tableau(["Priorité", "Signification", "Actifs"],
                         [[f'<span class="pastille" style="background:var(--{role})"></span>{e(p)}',
                           e(libelle), f'<span class="n">{int(compte_priorite.get(p, 0) or 0)}</span>']
                          for p, role, libelle in PRIORITES]))
    else:
        c.append('<p class="vide">Analyse de risque indisponible.</p>')

    # Feuille de route
    c.append("<h2>Feuille de route</h2>")
    if plan and plan.get("vagues"):
        c.append(f'<p>{e(plan.get("synthese", ""))}</p>')
        c.append(f'<p class="chapeau">Source : {e(origine_plan)}.</p>')
        c.append(retenir("gantt-vagues.svg", gantt(plan["vagues"])))
        rangees = []
        for v in plan["vagues"]:
            if not isinstance(v, dict):
                continue
            rangees.append([
                f'<span class="pastille" style="background:var(--vague-'
                f'{min(int(v.get("numero", 1) or 1), 3)})"></span>{e(v.get("numero", "—"))}',
                e(v.get("intitule", "—")),
                e(v.get("priorite", "—")),
                f'<span class="n">{e(v.get("effort_jours", 0))} j</span>',
                e(", ".join(v.get("dependances") or []) or "—"),
                f'<span class="n">{len(v.get("actifs") or [])}</span>',
                e(v.get("standard") or "—"),
            ])
        c.append(tableau(["Vague", "Intitulé", "Priorité", "Effort estimé",
                          "Dépendances", "Actifs", "Référence normative"], rangees))
        c.append("<h3>Actions recommandées</h3>")
        for v in plan["vagues"]:
            if isinstance(v, dict):
                c.append(f'<p><strong>Vague {e(v.get("numero", "?"))} — '
                         f'{e(v.get("intitule", ""))}.</strong> {e(v.get("action", ""))} '
                         f'<span class="quoi">{e(v.get("justification", ""))}</span></p>')
    else:
        c.append('<p class="vide">Aucun plan disponible : lancer <code>make reproduce</code> '
                 'ou la campagne d\'ablation.</p>')
    return page("Tableau de bord", "\n".join(c), genere_le)


def main() -> int:
    p = argparse.ArgumentParser(description="Génère le site public du projet.")
    p.add_argument("--racine", type=Path, default=Path("."), help="racine du dépôt")
    p.add_argument("--sortie", type=Path, default=Path("docs"),
                   help="dossier du site (défaut: docs, servi par GitHub Pages)")
    p.add_argument("--si", default="si_billing_A", help="SI illustré par le tableau de bord")
    args = p.parse_args()

    racine = args.racine
    metrics = lire_json(racine / "results" / "metrics.json") or {}
    ablation = lire_json(racine / "results" / "raw" / "ablation.json")
    cbom = lire_json(racine / "out" / f"cbom_{args.si}.json")
    detail = lire_json(racine / "results" / "raw" / f"{args.si}.json")

    if not metrics:
        print("results/metrics.json introuvable : lancer « make reproduce » d'abord.")
        return 2

    plan, origine = trouver_plan(racine)
    if plan is None:
        plan, origine = plan_de_repli(racine)

    genere_le = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    args.sortie.mkdir(parents=True, exist_ok=True)
    (args.sortie / "index.html").write_text(
        page_resultats(metrics, ablation, genere_le), encoding="utf-8")
    (args.sortie / "tableau-de-bord.html").write_text(
        page_tableau_de_bord(cbom, detail, plan, origine or "—", genere_le), encoding="utf-8")
    (args.sortie / ".nojekyll").write_text("", encoding="utf-8")

    # Les figures sont ecrites APRES le tableau de bord, qui est ce qui les
    # produit. Un `.svg` par figure, regenere a chaque execution.
    dossier_figures = racine / "results" / "figures"
    dossier_figures.mkdir(parents=True, exist_ok=True)
    for nom, fragment in FIGURES:
        (dossier_figures / nom).write_text(figure_autonome(fragment), encoding="utf-8")

    print(f"Site écrit dans {args.sortie}/")
    print(f"  index.html            page de résultats (§6.7)")
    print(f"  tableau-de-bord.html  tableau de bord et Gantt (§5.5, §5.4)")
    print(f"  plan : {origine or 'aucun'}")
    if FIGURES:
        print(f"Figures écrites dans {dossier_figures}/ : "
              + ", ".join(nom for nom, _ in FIGURES))
    else:
        print("Aucune figure produite : le tableau de bord n'a pas de données.")
    if not cbom:
        print(f"  ⚠ CBOM introuvable (out/cbom_{args.si}.json) : tableau de bord incomplet")
    if not ablation:
        print("  ⚠ ablation.json absent : section d'ablation en attente")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
