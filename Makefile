# ===========================================================================
# Makefile - pqc-copilot
# Cibles imposees par le sujet : test, reproduce, reproduce-small
# Les commandes Python s'executent dans l'environnement uv (« uv run »).
#
# Principe : chaque etape ecrit son resultat brut dans results/raw/,
# et « make metrics » est la SEULE etape qui ecrit results/metrics.json.
# ===========================================================================

.DEFAULT_GOAL := help
SHELL := /bin/bash

# L'ordre des cibles porte des invariants : « bench » et « audit » doivent
# preceder « metrics », seule cible autorisee a ecrire results/metrics.json.
# Une execution parallele les romprait silencieusement.
.NOTPARALLEL:

PY    := uv run python
SI_A  := data/si_billing_A
SI_B  := data/si_payroll_B
RAW   := results/raw
DUREE ?= 10
REPETITIONS ?= 3
# Evaluation reduite (integration continue)
MODELE_CI ?= qwen3:0.6b
DUREE_CI  ?= 1

# Doit refleter config/experiment.yaml (verification des empreintes a venir).
MODELES := qwen3:8b qwen3:4b qwen3:0.6b nomic-embed-text:latest

.PHONY: audit ablation ablation-propre help install test cov corpus modeles pki index inventaire \
        demo-build demo-certs demo-chain demo-ssh bench env metrics \
        site rapport rapport-docx audit-small reproduce reproduce-small clean

help:
	@echo "Cibles principales :"
	@echo "  make install          Installe l'environnement fige (uv sync --locked)"
	@echo "  make test             Lance la suite de tests (pytest)"
	@echo "  make cov              Tests avec couverture (>= 70 %)"
	@echo "  make reproduce        Chaine complete -> results/"
	@echo "  make reproduce-small  Version reduite pour la CI"
	@echo "  make ablation         Ablation : 3 configurations x 3 repetitions"
	@echo "  make ablation-propre  Ablation, en repartant de zero"
	@echo "  make clean            Supprime caches et artefacts regenerables"
	@echo ""
	@echo "Etapes unitaires :"
	@echo "  corpus modeles pki index inventaire"
	@echo "  demo-build demo-certs demo-chain demo-ssh bench audit env metrics"

# --- Environnement ---------------------------------------------------------
install:
	uv sync --locked

test:
	uv run pytest

cov:
	uv run pytest --cov=pqc_copilot --cov-report=term-missing --cov-fail-under=70

# --- Donnees d'entree ------------------------------------------------------
corpus:
	bash data/telecharger_standards.sh

modeles:
	@for m in $(MODELES); do \
	  if ollama list 2>/dev/null | awk 'NR>1{print $$1}' | grep -qx "$$m"; then \
	    echo "ok    $$m" ; \
	  else \
	    echo "pull  $$m" ; ollama pull "$$m" || exit 1 ; \
	  fi ; \
	done

pki:
	cd $(SI_A) && uv run python generate_pki.py
	cd $(SI_B) && uv run python generate_pki.py

index:
	$(PY) -m pqc_copilot.rag

# --- Evaluation deterministe (sans modele de langage) ----------------------
$(RAW):
	mkdir -p $(RAW)

inventaire: | $(RAW)
	$(PY) scripts/evaluer_si.py $(SI_A) -o $(RAW)/si_billing_A.json
	$(PY) scripts/evaluer_si.py $(SI_B) -o $(RAW)/si_payroll_B.json --nom "SI payroll (variante B)"

# --- Demonstrateur post-quantique ------------------------------------------
demo-build:
	docker build -t pqc-demo demonstrateur/

demo-certs: demo-build
	mkdir -p demonstrateur/pki
	docker run --rm -v "$(CURDIR)/demonstrateur/pki:/demo/pki" \
	  -v "$(CURDIR)/demonstrateur/gen_certs.sh:/demo/gen_certs.sh:ro" \
	  -w /demo/pki pqc-demo sh /demo/gen_certs.sh

demo-chain: demo-certs
	docker run --rm -v "$(CURDIR)/demonstrateur/pki:/demo/pki" \
	  -v "$(CURDIR)/demonstrateur/gen_chain.sh:/demo/gen_chain.sh:ro" \
	  -w /demo/pki pqc-demo sh /demo/gen_chain.sh

# S'execute sur l'HOTE : demo_ssh.sh exige OpenSSH >= 9.9
# (mlkem768x25519-sha256). A deplacer dans le conteneur pour une
# reproductibilite stricte -> point de suivi du Lot 3 bis.
demo-ssh: | $(RAW)
	@if ssh -Q kex 2>/dev/null | grep -qx 'mlkem768x25519-sha256'; then \
	  (cd demonstrateur && sh demo_ssh.sh) 2>&1 | tee $(RAW)/demo_ssh.log ; \
	else \
	  echo "!! OpenSSH local sans mlkem768x25519-sha256 (>= 9.9 requis)." ; \
	  echo "   Demonstration SSH ignoree ; prerequis documente dans le README." ; \
	fi

# bench_pqc ecrit results/metrics.json par defaut : on deplace sa sortie dans
# raw/ pour que l'agregation reste seule a produire results/metrics.json.
bench: demo-chain | $(RAW)
	$(PY) scripts/repeter_bench.py -n $(REPETITIONS) -d $(DUREE) -o $(RAW)/bench_pqc.json

# --- Tracabilite et agregation ---------------------------------------------
env:
	$(PY) scripts/capturer_environnement.py -o results/ENVIRONMENT.json

metrics: | $(RAW)
	$(PY) scripts/agreger_metrics.py -i $(RAW) -e results/ENVIRONMENT.json -o results/metrics.json

# --- Site public, genere depuis metrics.json (GitHub Pages) ----------------
site:
	$(PY) scripts/generer_site.py --sortie docs

# --- Figure du rapport : SVG engendre -> PNG, pour Word et l'impression ----
# Le SVG de results/figures/ est l'artefact engendre ; le PNG en est le rendu,
# car Word n'affiche pas un SVG insere par pandoc. La conversion est faite ici
# plutot qu'a la main, pour que la figure publiee ne puisse pas diverger des
# donnees. Sans rsvg-convert, le PNG deja versionne est conserve tel quel.
docs/figures/gantt-vagues.png: results/figures/gantt-vagues.svg
	@if command -v rsvg-convert >/dev/null ; then \
	  mkdir -p docs/figures ; \
	  rsvg-convert -w 1800 -b white -o $@ $< ; \
	  echo ">>> $@ regenere depuis $<" ; \
	else \
	  echo "!! rsvg-convert absent (apt install librsvg2-bin) : $@ conserve" ; \
	fi

# --- Rapport au format Word, pour relecture et export PDF manuels ----------
# Les styles sont ceux de Word par defaut : le document y sera plus long qu'en
# PDF engendre, et demandera un reglage des marges et du corps.
rapport-docx: docs/figures/gantt-vagues.png
	@command -v pandoc >/dev/null || { echo "!! pandoc absent" ; exit 1 ; }
	pandoc docs/rapport.md \
	  --from=gfm --to=docx \
	  --resource-path=docs \
	  --metadata title="Copilote multi-agents de migration post-quantique" \
	  --metadata lang=fr \
	  --table-of-contents --toc-depth=2 \
	  -o docs/rapport.docx
	@echo ">>> docs/rapport.docx ecrit ($$(du -h docs/rapport.docx | cut -f1))"

# --- Rapport technique : docs/rapport.md -> docs/rapport.pdf ---------------
# Le sujet exige le rapport a l'adresse docs/rapport.pdf. Il est PRODUIT sur la
# machine, et non depose a la main : la commande ci-dessous est la seule source
# du PDF publie.
#
# Chaine : pandoc traduit le Markdown en HTML5 autonome, weasyprint applique
# docs/rapport.css (format A4, numeros de page, veuves et orphelines) et rend le
# PDF. Aucun moteur TeX, aucune ressource distante.
#
# Prerequis, une seule fois :  sudo apt-get install -y pandoc weasyprint
rapport: docs/figures/gantt-vagues.png
	@command -v pandoc     >/dev/null || { echo "!! pandoc absent : sudo apt-get install -y pandoc" ; exit 1 ; }
	@command -v weasyprint >/dev/null || { echo "!! weasyprint absent : sudo apt-get install -y weasyprint" ; exit 1 ; }
	pandoc docs/rapport.md \
	  --from=gfm --to=html5 --standalone \
	  --metadata title="Copilote multi-agents de migration post-quantique" \
	  --metadata lang=fr \
	  --css=rapport.css \
	  --table-of-contents --toc-depth=1 \
	  -o docs/rapport.html
	cd docs && weasyprint rapport.html rapport.pdf
	@echo ">>> docs/rapport.pdf ecrit ($$(du -h docs/rapport.pdf | cut -f1))"
	@echo -n ">>> pages (le sujet en demande 12 a 20) : "
	@pdfinfo docs/rapport.pdf 2>/dev/null | awk '/^Pages/{print $$2}' \
	  || python3 -c "import pypdf;print(len(pypdf.PdfReader('docs/rapport.pdf').pages))" 2>/dev/null \
	  || echo "non compte (installer poppler-utils pour le savoir)"

# --- Evaluation reduite ----------------------------------------------------
# Une execution du copilote avec le tres petit modele. Tolerante a l'absence
# d'Ollama et a l'echec de l'execution : l'integration continue doit exercer la
# chaine, pas dependre de la disponibilite d'un modele local.
audit-small: | $(RAW)
	@if command -v ollama >/dev/null 2>&1; then \
	  echo ">>> index RAG puis audit reduit ($(MODELE_CI))" ; \
	  $(PY) -m pqc_copilot.rag || echo "!! index RAG indisponible" ; \
	  $(PY) scripts/run_audit.py --auto --si $(SI_A) --modele $(MODELE_CI) \
	    --sortie $(RAW)/audit_small.json --traces traces/audit_small.jsonl \
	    || echo "!! audit reduit non concluant : la chaine continue" ; \
	else \
	  echo ">>> ollama absent : index RAG et audit reduit ignores" ; \
	fi

# --- Audit complet du copilote ---------------------------------------------
# Cinq agents, modele principal de config/experiment.yaml. Produit les metriques
# DEPENDANT DU MODELE que la liste de controle de l'annexe B demande de comparer
# a des tolerances declarees : sans cette cible, « make reproduce » n'en produit
# aucune et la case correspondante est inverifiable.
#
# ATTENTION a l'ordre : le Demonstrateur appelle bench_pqc, qui ecrit
# results/metrics.json. « audit » doit donc preceder « metrics », sinon
# l'agregation est ecrasee. C'est pourquoi .NOTPARALLEL est declare plus haut.
audit: index | $(RAW)
	$(PY) scripts/run_audit.py --auto --si $(SI_A) \
	  --sortie $(RAW)/audit.json --traces traces/audit.jsonl

# --- Etude d'ablation (exigence §6.2) --------------------------------------
# Quatre configurations x trois repetitions (le seuil minimal du sujet est de
# trois configurations ; la reference sans modele de langage s'y ajoute). Hors de
# « reproduce » : la campagne dure plusieurs heures et sa duree est annoncee
# dans AUDIT.md. La campagne est REPRENABLE — une repetition dont le fichier de
# resultat existe deja est reprise au lieu d'etre rejouee.
ablation: index | $(RAW)
	$(PY) scripts/campagne_ablation.py --si $(SI_A) \
	  --repetitions $(REPETITIONS) --configs a,b,c,d

# Rejoue la campagne entiere. A utiliser apres une correction du code : sinon la
# reprise reutilise des resultats produits par la version precedente.
ablation-propre:
	rm -rf results/ablation traces/ablation
	$(MAKE) ablation

# --- Chaines completes ------------------------------------------------------
# « index » n'est plus liste explicitement : « audit » l'exige, et make le
# construit juste avant lui. L'inscrire deux fois le reconstruirait deux fois.
reproduce: install modeles corpus pki inventaire demo-chain bench demo-ssh audit env metrics site
	@echo ""
	@echo ">>> reproduce termine. Resultats dans results/, site dans docs/."

# Evaluation reduite pour l'integration continue : pas de demonstrateur Docker,
# un seul passage du banc, un tres petit modele.
reproduce-small: install corpus pki inventaire audit-small env metrics site
	@echo ""
	@echo ">>> reproduce-small termine (evaluation reduite)."

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
