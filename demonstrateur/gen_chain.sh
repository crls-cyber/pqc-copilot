#!/bin/sh
# gen_chain.sh — chaine de certificats ML-DSA-65 a trois niveaux :
# racine (CA auto-signee) -> intermediaire (CA, signee par la racine) ->
# feuille (serveur, signee par l'intermediaire). Sert a mesurer l'impact d'une
# vraie chaine post-quantique sur la taille de la poignee de main TLS (le message
# Certificate transporte feuille + intermediaire ; la racine est l'ancre de
# confiance, non envoyee). Prevu pour le conteneur pqc-demo (OpenSSL 3.5),
# execute dans pki/.
set -eu

D=chain
mkdir -p "$D"

# --- Racine : CA auto-signee ---
openssl genpkey -algorithm ML-DSA-65 -out "$D/root.key"
openssl req -x509 -key "$D/root.key" -out "$D/root.crt" -days 3650 \
    -subj "/CN=PQC Demo Root CA" \
    -addext "basicConstraints=critical,CA:TRUE" \
    -addext "keyUsage=critical,keyCertSign,cRLSign"

# --- Intermediaire : CA signee par la racine ---
openssl genpkey -algorithm ML-DSA-65 -out "$D/inter.key"
openssl req -new -key "$D/inter.key" -out "$D/inter.csr" -subj "/CN=PQC Demo Intermediate CA"
cat > "$D/ext_inter.cnf" <<EOF
basicConstraints=critical,CA:TRUE,pathlen:0
keyUsage=critical,keyCertSign,cRLSign
EOF
openssl x509 -req -in "$D/inter.csr" -CA "$D/root.crt" -CAkey "$D/root.key" \
    -CAcreateserial -days 1825 -extfile "$D/ext_inter.cnf" -out "$D/inter.crt"

# --- Feuille : serveur signe par l'intermediaire ---
openssl genpkey -algorithm ML-DSA-65 -out "$D/leaf.key"
openssl req -new -key "$D/leaf.key" -out "$D/leaf.csr" -subj "/CN=demo.pqc.local"
cat > "$D/ext_leaf.cnf" <<EOF
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=serverAuth
subjectAltName=DNS:demo.pqc.local
EOF
openssl x509 -req -in "$D/leaf.csr" -CA "$D/inter.crt" -CAkey "$D/inter.key" \
    -CAcreateserial -days 365 -extfile "$D/ext_leaf.cnf" -out "$D/leaf.crt"

# Chaine servie au client = feuille + intermediaire (racine = ancre, non envoyee)
cat "$D/leaf.crt" "$D/inter.crt" > "$D/chaine.pem"

echo "=== verification de la chaine ==="
openssl verify -CAfile "$D/root.crt" -untrusted "$D/inter.crt" "$D/leaf.crt"

echo "=== tailles DER (octets) ==="
for c in root inter leaf; do
    printf "  %-6s : %6s o\n" "$c" "$(openssl x509 -in "$D/$c.crt" -outform DER | wc -c)"
done
dl=$(openssl x509 -in "$D/leaf.crt" -outform DER | wc -c)
di=$(openssl x509 -in "$D/inter.crt" -outform DER | wc -c)
printf "  message Certificate (feuille + intermediaire) : %s o\n" "$(( dl + di ))"
