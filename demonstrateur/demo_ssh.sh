#!/bin/sh
# demo_ssh.sh — demontre l'echange de cles hybride post-quantique de SSH :
# mlkem768x25519-sha256 (ML-KEM-768 + X25519), propose par OpenSSH recent (>= 9.9).
# Monte un sshd de test (mode debug -d : mono-connexion, non-forkant, sans etre
# root), s'y connecte en forcant le KEX hybride, et capture la ligne de
# negociation cote client ET cote serveur. L'authentification echoue (aucun
# utilisateur configure), mais l'echange de cles a lieu AVANT l'authentification :
# c'est lui qu'on demontre.
#
# Prerequis : OpenSSH >= 9.9 (mlkem768x25519-sha256). A executer sur l'hote.
set -eu

KEX=mlkem768x25519-sha256
PORT=2222

echo "OpenSSH : $(ssh -V 2>&1)"
echo "KEX hybrides post-quantiques disponibles :"
ssh -Q kex | grep -iE 'mlkem|sntrup' | sed 's/^/  - /'

if ! ssh -Q kex | grep -qx "$KEX"; then
    echo "!! $KEX indisponible sur cet OpenSSH (>= 9.9 requis)" >&2
    exit 1
fi

DIR=$(mktemp -d)
sshd=0
trap 'kill "$sshd" 2>/dev/null || true; rm -rf "$DIR"' EXIT
ssh-keygen -t ed25519 -f "$DIR/hostkey" -N "" -q
cat > "$DIR/sshd_config" <<EOF
HostKey $DIR/hostkey
KexAlgorithms $KEX
EOF

# sshd -d : mode test, une connexion, non-forkant, tourne sans privileges.
/usr/sbin/sshd -d -p "$PORT" -f "$DIR/sshd_config" -E "$DIR/sshd.log" &
sshd=$!
sleep 1

echo
echo "=== connexion en forcant KexAlgorithms=$KEX ==="
negocie=$(ssh -v -p "$PORT" \
    -o KexAlgorithms="$KEX" \
    -o StrictHostKeyChecking=no \
    -o UserKnownHostsFile=/dev/null \
    -o BatchMode=yes \
    demo@localhost true 2>&1 | grep -i "kex: algorithm:" | head -1 || true)

echo "cote client  : ${negocie:-(rien capture)}"
serveur=$(grep -i "kex: algorithm:" "$DIR/sshd.log" 2>/dev/null | head -1 || true)
echo "cote serveur : ${serveur:-(rien capture)}"

echo
if echo "$negocie" | grep -q "$KEX"; then
    echo "RESULTAT : echange de cles hybride post-quantique $KEX negocie avec succes."
else
    echo "RESULTAT : KEX $KEX NON confirme (voir ci-dessus)." >&2
    exit 1
fi
