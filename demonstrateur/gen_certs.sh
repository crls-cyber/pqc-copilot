#!/bin/sh
# gen_certs.sh — certificats serveur auto-signés, un par algorithme de signature :
# post-quantiques ML-DSA-65 et SLH-DSA-SHA2-192f / 192s, classiques ECDSA P-256 /
# RSA-2048. Prévu pour le conteneur pqc-demo (OpenSSL 3.5), exécuté dans le dossier
# de sortie. SLH-DSA-192s signe lentement : la génération du cert auto-signé
# correspondant prend quelques secondes (normal).
set -eu

SUBJ="/CN=demo.pqc.local"
DAYS=365

gen() {
    nom="$1"; shift
    openssl genpkey "$@" -out "${nom}.key"
    openssl req -x509 -key "${nom}.key" -out "${nom}.crt" -days "$DAYS" -subj "$SUBJ"
}

gen server-mldsa65     -algorithm ML-DSA-65
gen server-slhdsa192f  -algorithm SLH-DSA-SHA2-192f
gen server-slhdsa192s  -algorithm SLH-DSA-SHA2-192s
gen server-ecdsa-p256  -algorithm EC  -pkeyopt ec_paramgen_curve:P-256
gen server-rsa2048     -algorithm RSA -pkeyopt rsa_keygen_bits:2048

echo "=== certificats générés ==="
for n in server-mldsa65 server-slhdsa192f server-slhdsa192s server-ecdsa-p256 server-rsa2048; do
    sig=$(openssl x509 -in "${n}.crt" -noout -text \
          | grep -i "signature algorithm" | head -1 \
          | sed 's/^[[:space:]]*Signature Algorithm:[[:space:]]*//')
    printf "  %-22s sig=%-24s cle=%6s o  cert=%6s o\n" \
           "$n" "$sig" "$(wc -c < ${n}.key)" "$(wc -c < ${n}.crt)"
done
