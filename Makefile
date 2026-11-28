# ===========================================================================
# Makefile — pqc-copilot
# Cibles principales imposées par le sujet : test, reproduce, reproduce-small
# Les commandes Python s'exécutent dans l'environnement uv (via « uv run »).
# ===========================================================================

.DEFAULT_GOAL := help

.PHONY: help install test cov demo-build demo-certs bench reproduce reproduce-small clean

help:
	@echo "Cibles disponibles :"
	@echo "  make install          Installe l'environnement fige (uv sync)"
	@echo "  make test             Lance la suite de tests (pytest)"
	@echo "  make cov              Lance les tests avec couverture (>=70%)"
	@echo "  make bench             Mesure le demonstrateur PQC (Docker + OpenSSL 3.5)"
	@echo "  make reproduce        Reconstruit results/ (pipeline complet)"
	@echo "  make reproduce-small  Version reduite pour la CI (petit modele)"
	@echo "  make clean            Supprime caches et artefacts regenerables"

install:
	uv sync

test:
	uv run pytest

reproduce:
	@echo ">>> reproduce : pipeline complet pas encore implemente (lots 1 a 4)"

reproduce-small:
	@echo ">>> reproduce-small : pipeline reduit pas encore implemente (lots 1 a 4)"

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

cov:
	uv run pytest --cov=pqc_copilot --cov-report=term-missing --cov-fail-under=70

# --- Demonstrateur post-quantique (Lot 2) ---
DUREE ?= 2

demo-build:
	docker build -t pqc-demo demonstrateur/

demo-certs: demo-build
	mkdir -p demonstrateur/pki
	docker run --rm -v "$(CURDIR)/demonstrateur/pki:/demo/pki" \
	  -v "$(CURDIR)/demonstrateur/gen_certs.sh:/demo/gen_certs.sh:ro" \
	  -w /demo/pki pqc-demo sh /demo/gen_certs.sh

bench: demo-certs
	uv run python -m pqc_copilot.outils.bench_pqc $(DUREE)
