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

.PHONY: help install test cov corpus modeles pki index inventaire \
        demo-build demo-certs demo-chain demo-ssh bench env metrics \
        site audit-small reproduce reproduce-small clean

help:
	@echo "Cibles principales :"
	@echo "  make install          Installe l'environnement fige (uv sync --locked)"
	@echo "  make test             Lance la suite de tests (pytest)"
	@echo "  make cov              Tests avec couverture (>= 70 %)"
	@echo "  make reproduce        Chaine complete -> results/"
	@echo "  make reproduce-small  Version reduite pour la CI"
	@echo "  make clean            Supprime caches et artefacts regenerables"
	@echo ""
	@echo "Etapes unitaires :"
	@echo "  corpus modeles pki index inventaire"
	@echo "  demo-build demo-certs demo-chain demo-ssh bench env metrics"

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

# --- Chaines completes ------------------------------------------------------
# Partie deterministe uniquement a ce stade : l'execution du copilote et les
# campagnes d'ablation y seront branchees une fois la variante B disponible.
# --- Site public (GitHub Pages) --------------------------------------------
site:
	$(PY) scripts/generer_site.py --sortie docs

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

reproduce: install modeles corpus pki index inventaire demo-chain bench demo-ssh env metrics site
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
