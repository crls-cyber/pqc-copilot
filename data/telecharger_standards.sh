#!/usr/bin/env bash
# ===========================================================================
# telecharger_standards.sh - corpus RAG du projet pqc-copilot
#
# Telecharge les 6 standards de reference, puis VERIFIE leurs empreintes
# contre data/standards/SHA256SUMS.txt (reference figee et versionnee).
#
# Les 6 documents sont desormais recuperes automatiquement. L'avis de l'ANSSI
# etait bloque par un WAF (Incapsula) sur l'ancien chemin cyber.gouv.fr ;
# il est servi depuis l'hote messervices.cyber.gouv.fr. Verifie le 30/11/2026 :
# empreinte identique a celle du document archive manuellement au Lot 3.
#
# Usage   : bash data/telecharger_standards.sh
#
# Options : REGEN_SUMS=1 bash data/telecharger_standards.sh
#           -> regenere SHA256SUMS.txt au lieu de le verifier.
#              A n'utiliser que si une mise a jour amont est ASSUMEE : les
#              metriques calculees sur l'ancien corpus ne sont alors plus
#              comparables, et l'index RAG doit etre reconstruit.
# ===========================================================================
set -euo pipefail
shopt -s nullglob

DEST="data/standards"
SUMS="$DEST/SHA256SUMS.txt"
ATTENDU=6

if [ ! -d "data" ]; then
  echo "!! A lancer depuis la racine du depot (le dossier data/ doit exister)." >&2
  exit 1
fi

mkdir -p "$DEST"

telecharger() {
  local fichier="$1" url="$2"
  echo "-> $fichier"
  curl -fSL --retry 3 -o "$DEST/$fichier" "$url"
}

# --- 5 documents sans particularite ----------------------------------------
telecharger "FIPS-203-ML-KEM.pdf"         "https://nvlpubs.nist.gov/nistpubs/fips/nist.fips.203.pdf"
telecharger "FIPS-204-ML-DSA.pdf"         "https://nvlpubs.nist.gov/nistpubs/fips/nist.fips.204.pdf"
telecharger "FIPS-205-SLH-DSA.pdf"        "https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.205.pdf"
telecharger "NIST-IR-8547-transition.pdf" "https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf"
telecharger "ANSSI-FT-11-TLS-1.3.pdf"     "https://messervices.cyber.gouv.fr/documents-guides/transition_post_quantique_tls_1_3.pdf"

# --- 6e document : avis de l'ANSSI (suivi 2023, 21/12/2023) ----------------
# ATTENTION, piege de nommage : le MEME hote sert aussi le fichier
#   anssi-avis-migration-vers-la-cryptographie-post-quantique.pdf
# qui est l'avis d'ORIGINE du 14/04/2022, et non le suivi 2023.
# L'URL ci-dessous contient des espaces (%20) et une apostrophe (%27) :
# ne pas les "nettoyer", le telechargement echouerait.
AVIS="ANSSI-avis-migration-2023.pdf"
AVIS_URL="https://messervices.cyber.gouv.fr/documents-guides/Avis%20de%20l%27ANSSI%20sur%20la%20migration%20vers%20la%20cryptographie.pdf"
AVIS_PAGE="https://cyber.gouv.fr/publications/avis-de-lanssi-sur-la-migration-vers-la-cryptographie-post-quantique-0"

if ! telecharger "$AVIS" "$AVIS_URL"; then
  echo >&2
  echo "!! Echec du telechargement automatique de $AVIS." >&2
  echo "   Repli manuel : ouvrir dans un NAVIGATEUR" >&2
  echo "     $AVIS_PAGE" >&2
  echo "   puis enregistrer le PDF sous : $DEST/$AVIS" >&2
  echo "   et relancer ce script." >&2
  exit 1
fi

# --- Controle du nombre de documents ---------------------------------------
pdfs=( "$DEST"/*.pdf )
if [ "${#pdfs[@]}" -ne "$ATTENDU" ]; then
  echo >&2
  echo "!! ${#pdfs[@]} PDF presents dans $DEST, $ATTENDU attendus." >&2
  exit 1
fi

# --- Verification (ou regeneration) des empreintes -------------------------
regen=0
if [ "${REGEN_SUMS:-0}" = "1" ]; then
  regen=1
fi
if [ ! -f "$SUMS" ]; then
  regen=1
else
  lignes=$(grep -c '[^[:space:]]' "$SUMS" || true)
  if [ "$lignes" -ne "$ATTENDU" ]; then
    echo "!! $SUMS contient $lignes empreintes au lieu de $ATTENDU -> regeneration."
    regen=1
  fi
fi

echo
if [ "$regen" -eq 1 ]; then
  sha256sum "$DEST"/*.pdf > "$SUMS"
  cat "$SUMS"
  echo
  echo ">>> Reference REGENEREE. Relire ce fichier, puis le committer."
else
  echo ">>> Verification des empreintes contre $SUMS"
  if sha256sum -c "$SUMS"; then
    echo ">>> Corpus conforme a la reference figee ($ATTENDU documents)."
  else
    echo >&2
    echo "!! Au moins un document differe de la reference figee." >&2
    echo "   Un standard a ete mis a jour en amont. Les metriques calculees" >&2
    echo "   sur l'ancien corpus ne sont plus comparables : il faudrait" >&2
    echo "   reconstruire l'index RAG puis rejouer l'evaluation." >&2
    echo "   Si ce changement est assume : REGEN_SUMS=1 bash $0" >&2
    exit 1
  fi
fi
