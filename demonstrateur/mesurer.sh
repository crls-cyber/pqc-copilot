#!/bin/sh
# mesurer.sh — collecte les mesures brutes du démonstrateur TLS post-quantique.
# Prévu pour le conteneur pqc-demo (OpenSSL 3.5), exécuté dans demonstrateur/pki.
# Émet des lignes « cle=valeur » (catégorie.sous.libelle=nombre) sur la sortie
# standard ; bench_pqc (Python) les parse et les analyse. Aucune dépendance
# autre qu'OpenSSL. Durée des mesures s_time : variable DUREE (défaut 2 s).
set -eu

MSG=/tmp/msg
printf "message de test pour signature" > "$MSG"
DUREE="${DUREE:-2}"
PORT=4433

echo "env.openssl=$(openssl version)"

# ---------------------------------------------------------------------------
# Tailles (déterministes), en DER = octets réellement transmis
# ---------------------------------------------------------------------------
# Signature : ML-DSA signe le message brut (-rawin), ECDSA/RSA signent un hash.
sig_mldsa() { openssl pkeyutl -sign -inkey "$1.key" -rawin -in "$MSG" -out /tmp/sig 2>/dev/null; wc -c < /tmp/sig; }
sig_hash()  { openssl dgst -sha256 -sign "$1.key" -out /tmp/sig "$MSG" 2>/dev/null; wc -c < /tmp/sig; }

echo "taille.signature.ML-DSA-65=$(sig_mldsa server-mldsa65)"
echo "taille.signature.ECDSA-P256=$(sig_hash server-ecdsa-p256)"
echo "taille.signature.RSA-2048=$(sig_hash server-rsa2048)"

for pair in "ML-DSA-65:server-mldsa65" "ECDSA-P256:server-ecdsa-p256" "RSA-2048:server-rsa2048"; do
    label=${pair%%:*}
    file=${pair#*:}
    echo "taille.pubkey_sig.${label}=$(openssl pkey -in ${file}.key -pubout -outform DER 2>/dev/null | wc -c)"
    echo "taille.cert.${label}=$(openssl x509 -in ${file}.crt -outform DER 2>/dev/null | wc -c)"
done

# Clés publiques d'échange (KEM)
openssl genpkey -algorithm ML-KEM-768 -out /tmp/mlkem.key 2>/dev/null
openssl genpkey -algorithm X25519     -out /tmp/x25519.key 2>/dev/null
echo "taille.kem_pubkey.ML-KEM-768=$(openssl pkey -in /tmp/mlkem.key -pubout -outform DER 2>/dev/null | wc -c)"
echo "taille.kem_pubkey.X25519=$(openssl pkey -in /tmp/x25519.key -pubout -outform DER 2>/dev/null | wc -c)"

# ---------------------------------------------------------------------------
# Temps de handshake (s_time → handshakes/seconde), par configuration
# ---------------------------------------------------------------------------
mesure_hs() {  # $1=fichier cert, $2=groupe, $3=libellé
    openssl s_server -accept "$PORT" -tls1_3 -cert "$1.crt" -key "$1.key" \
        -groups "$2" -quiet &
    srv=$!
    sleep 1
    cps=$(openssl s_time -connect "localhost:$PORT" -new -time "$DUREE" 2>/dev/null \
          | grep "connections/user sec" \
          | sed -E 's/.*; *([0-9.]+) connections\/user sec.*/\1/')
    kill "$srv" 2>/dev/null || true
    wait "$srv" 2>/dev/null || true
    echo "temps.handshake_cps.$3=${cps:-0}"
}

mesure_hs server-ecdsa-p256 X25519         ECDSA-P256_X25519
mesure_hs server-ecdsa-p256 X25519MLKEM768 ECDSA-P256_X25519MLKEM768
mesure_hs server-rsa2048    X25519         RSA-2048_X25519
mesure_hs server-mldsa65    X25519         ML-DSA-65_X25519
mesure_hs server-mldsa65    X25519MLKEM768 ML-DSA-65_X25519MLKEM768
