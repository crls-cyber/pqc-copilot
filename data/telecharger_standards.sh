#!/usr/bin/env bash
# Telecharge les standards de reference pour le RAG (corpus regenerable).
# 5 documents sont recuperes automatiquement. Le 6e (avis ANSSI migration 2023)
# est protege par un WAF (Incapsula) qui bloque les clients non-navigateur :
# il doit etre telecharge manuellement dans un navigateur (voir ci-dessous).
# Usage : bash data/telecharger_standards.sh
set -euo pipefail

DEST="data/standards"
mkdir -p "$DEST"

telecharger() {
  local fichier="$1" url="$2"
  echo "-> $fichier"
  curl -fSL --retry 3 -o "$DEST/$fichier" "$url"
}

# --- 5 documents accessibles directement ---
telecharger "FIPS-203-ML-KEM.pdf"         "https://nvlpubs.nist.gov/nistpubs/fips/nist.fips.203.pdf"
telecharger "FIPS-204-ML-DSA.pdf"         "https://nvlpubs.nist.gov/nistpubs/fips/nist.fips.204.pdf"
telecharger "FIPS-205-SLH-DSA.pdf"        "https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.205.pdf"
telecharger "NIST-IR-8547-transition.pdf" "https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf"
telecharger "ANSSI-FT-11-TLS-1.3.pdf"     "https://messervices.cyber.gouv.fr/documents-guides/transition_post_quantique_tls_1_3.pdf"

# --- 6e document : telechargement manuel (WAF Incapsula) ---
AVIS="$DEST/ANSSI-avis-migration-2023.pdf"
AVIS_SHA="d1d67cc3d6a3252530f86a6cba88591983f7a20b3799b3c453e9dced9fa9eea3"
if [ ! -f "$AVIS" ]; then
  echo
  echo "!! MANQUANT : $AVIS"
  echo "   Protege par un WAF : a telecharger dans un NAVIGATEUR depuis"
  echo "   https://cyber.gouv.fr/publications/avis-de-lanssi-sur-la-migration-vers-la-cryptographie-post-quantique-0"
  echo "   puis enregistrer sous : $AVIS"
  echo "   SHA256 attendu : $AVIS_SHA"
fi

echo
echo "Empreintes SHA256 (tracabilite) :"
sha256sum "$DEST"/*.pdf | tee "$DEST/SHA256SUMS.txt"
