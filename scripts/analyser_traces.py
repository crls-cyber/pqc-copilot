"""Analyse les horodatages d'un journal JSONL : où part le temps du pipeline.

Chaque entrée du journal est écrite APRÈS l'opération qui la précède (réponse du
modèle ou exécution d'outil). Le délai entre deux entrées consécutives mesure
donc le temps de cette opération. On agrège par agent et on liste les étapes
les plus longues.

Usage : uv run python scripts/analyser_traces.py [traces/pipeline_complet.jsonl]
"""
import collections
import json
import sys
from datetime import datetime

chemin = sys.argv[1] if len(sys.argv) > 1 else "traces/pipeline_complet.jsonl"
entrees = [json.loads(l) for l in open(chemin, encoding="utf-8") if l.strip()]


def t(e):
    return datetime.fromisoformat(e["horodatage"])


if not entrees:
    print("Journal vide.")
    sys.exit(0)

total = (t(entrees[-1]) - t(entrees[0])).total_seconds()
print(f"{len(entrees)} entrees | duree journalisee : {total:.0f} s ({total/60:.1f} min)\n")

par_agent = collections.defaultdict(float)
par_type = collections.defaultdict(float)
longues = []

prec = None
for e in entrees:
    ts = t(e)
    if prec is not None:
        d = (ts - prec).total_seconds()
        ag = e.get("agent", "?")
        par_agent[ag] += d
        # nature de l'étape qui vient de se terminer
        nature = f"outil:{e['outil']}" if e["type"] == "appel_outil" else "message(LLM)"
        par_type[nature.split(":")[0] if "outil" in nature else "message(LLM)"] += d
        longues.append((d, ag, nature, e.get("contenu", "")[:50]))
    prec = ts

print("--- Temps par agent ---")
for ag, d in sorted(par_agent.items(), key=lambda x: -x[1]):
    print(f"  {ag:16s} {d:7.1f} s  ({100*d/total:4.1f} %)")

print("\n--- Temps par nature d'etape ---")
for nat, d in sorted(par_type.items(), key=lambda x: -x[1]):
    print(f"  {nat:16s} {d:7.1f} s  ({100*d/total:4.1f} %)")

print("\n--- 10 etapes les plus longues ---")
for d, ag, nature, apercu in sorted(longues, reverse=True)[:10]:
    print(f"  {d:7.1f} s  [{ag}] {nature}  {apercu}")
