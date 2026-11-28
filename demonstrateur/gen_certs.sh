#!/bin/sh
# gen_certs.sh — trois certificats serveur auto-signés, un par algorithme de
# signature : ML-DSA-65 (post-quantique) et ECDSA P-256 / RSA-2048 (classiques).
# Prévu pour le conteneur pqc-demo (OpenSSL 3.5), exécuté dans le dossier de sortie.
set -eu

SUBJ="/CN=demo.pqc.local"
DAYS=365

gen() {
    nom="$1"; shift
    openssl genpkey "$@" -out "${nom}.key"
    openssl req -x509 -key "${nom}.key" -out "${nom}.crt" -days "$DAYS" -subj "$SUBJ"
}

gen server-mldsa65    -algorithm ML-DSA-65
gen server-ecdsa-p256 -algorithm EC  -pkeyopt ec_paramgen_curve:P-256
gen server-rsa2048    -algorithm RSA -pkeyopt rsa_keygen_bits:2048

echo "=== certificats générés ==="
for n in server-mldsa65 server-ecdsa-p256 server-rsa2048; do
    sig=$(openssl x509 -in "${n}.crt" -noout -text \
          | grep -i "signature algorithm" | head -1 \
          | sed 's/^[[:space:]]*Signature Algorithm:[[:space:]]*//')
    printf "  %-20s sig=%-22s cle=%5s o  cert=%5s o\n" \
           "$n" "$sig" "$(wc -c < ${n}.key)" "$(wc -c < ${n}.crt)"
done
