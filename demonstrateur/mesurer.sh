#!/bin/sh
# mesurer.sh — collecte les mesures brutes du démonstrateur TLS post-quantique.
# Prévu pour le conteneur pqc-demo (OpenSSL 3.5), exécuté dans demonstrateur/pki.
# Émet des lignes « cle=valeur » (catégorie.sous.libelle=nombre) sur la sortie
# standard ; bench_pqc (Python) les parse et les analyse. Aucune dépendance autre
# qu'OpenSSL. Durée des mesures s_time : variable DUREE (défaut 2 s). Itérations
# des chronométrages de signature : NG/NS/NV (keygen/sign/verify).
set -eu

MSG=/tmp/msg
printf "message de test pour signature" > "$MSG"
DUREE="${DUREE:-2}"
NG="${NG:-10}"   # iterations keygen
NS="${NS:-5}"    # iterations signature (bornees par SLH-DSA-192s, lent a signer)
NV="${NV:-10}"   # iterations verification
PORT=4433

echo "env.openssl=$(openssl version)"

# ---------------------------------------------------------------------------
# Tailles (déterministes), en DER = octets réellement transmis
# ---------------------------------------------------------------------------
# Signature : ML-DSA et SLH-DSA signent le message brut (-rawin), ECDSA/RSA un hash.
sig_rawin() { openssl pkeyutl -sign -inkey "$1.key" -rawin -in "$MSG" -out /tmp/sig 2>/dev/null; wc -c < /tmp/sig; }
sig_hash()  { openssl dgst -sha256 -sign "$1.key" -out /tmp/sig "$MSG" 2>/dev/null; wc -c < /tmp/sig; }

echo "taille.signature.ML-DSA-65=$(sig_rawin server-mldsa65)"
echo "taille.signature.SLH-DSA-192f=$(sig_rawin server-slhdsa192f)"
echo "taille.signature.SLH-DSA-192s=$(sig_rawin server-slhdsa192s)"
echo "taille.signature.ECDSA-P256=$(sig_hash server-ecdsa-p256)"
echo "taille.signature.RSA-2048=$(sig_hash server-rsa2048)"

for pair in "ML-DSA-65:server-mldsa65" "SLH-DSA-192f:server-slhdsa192f" \
            "SLH-DSA-192s:server-slhdsa192s" "ECDSA-P256:server-ecdsa-p256" \
            "RSA-2048:server-rsa2048"; do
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

# Chiffre d'encapsulation : ce que le serveur renvoie reellement dans l'echange
# hybride, et la grandeur qui grossit le plus dans un ClientHello/ServerHello.
# X25519 n'a pas d'equivalent : ce n'est pas un KEM mais un echange Diffie-Hellman,
# ou le pair renvoie une cle publique ephemere (deja mesuree ci-dessus).
# Le « if » couvre une base OpenSSL sans -encap : la mesure manque alors, mais
# le banc continue (analyser() tolere une famille absente).
if openssl pkeyutl -encap -inkey /tmp/mlkem.key -secret /tmp/kem.sec -out /tmp/kem.ct 2>/dev/null; then
    echo "taille.kem_chiffre.ML-KEM-768=$(wc -c < /tmp/kem.ct)"
fi

# Chaîne de certificats ML-DSA (racine -> intermediaire -> feuille), si generee
# par gen_chain.sh. Le message Certificate du handshake = feuille + intermediaire
# (la racine est l'ancre de confiance, non envoyee).
if [ -f chain/leaf.crt ] && [ -f chain/inter.crt ] && [ -f chain/root.crt ]; then
    cr=$(openssl x509 -in chain/root.crt  -outform DER 2>/dev/null | wc -c)
    ci=$(openssl x509 -in chain/inter.crt -outform DER 2>/dev/null | wc -c)
    cl=$(openssl x509 -in chain/leaf.crt  -outform DER 2>/dev/null | wc -c)
    echo "taille.chaine.cert_root=$cr"
    echo "taille.chaine.cert_inter=$ci"
    echo "taille.chaine.cert_leaf=$cl"
    echo "taille.chaine.handshake_certs=$(( cl + ci ))"
fi

# ---------------------------------------------------------------------------
# Temps des opérations de signature (µs/op), N itérations.
# openssl speed ne connaît pas ML-DSA/SLH-DSA : on chronomètre nous-mêmes.
# ---------------------------------------------------------------------------
chrono() {  # $1=N ; $2.. = commande. Renvoie microsecondes/op (entier, arith. shell).
    n=$1; shift
    d=$(date +%s%N)
    i=0
    while [ "$i" -lt "$n" ]; do "$@" >/dev/null 2>&1; i=$((i + 1)); done
    f=$(date +%s%N)
    echo $(( (f - d) / 1000 / n ))
}

op_keygen() { openssl genpkey -algorithm "$1" -out /tmp/k.key; }
op_sign()   { openssl pkeyutl -sign   -inkey "$1.key" -rawin -in "$MSG" -out /tmp/s.sig; }
op_verify() { openssl pkeyutl -verify -inkey "$1.key" -rawin -in "$MSG" -sigfile /tmp/s.sig; }

mesurer_op() {  # $1=label  $2=fichier_cle  $3=algo_genpkey
    echo "temps.op_us.$1.keygen=$(chrono "$NG" op_keygen "$3")"
    echo "temps.op_us.$1.sign=$(chrono "$NS" op_sign "$2")"       # laisse une signature valide dans /tmp/s.sig
    echo "temps.op_us.$1.verify=$(chrono "$NV" op_verify "$2")"
}

mesurer_op ML-DSA-65    server-mldsa65    ML-DSA-65
mesurer_op SLH-DSA-192f server-slhdsa192f SLH-DSA-SHA2-192f
mesurer_op SLH-DSA-192s server-slhdsa192s SLH-DSA-SHA2-192s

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
