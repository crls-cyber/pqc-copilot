# Démonstrateur TLS post-quantique — environnement OpenSSL 3.5 figé.
# Debian 13 « Trixie » fournit OpenSSL 3.5 (ML-KEM, ML-DSA, X25519MLKEM768 natifs).
FROM debian:trixie-slim

# OpenSSL (3.5) pour la crypto ; ca-certificates pour un socle propre.
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /demo

# Garde-fou de build. On ne verifie pas un numero de version mais la PROPRIETE
# qui compte : la presence des quatre primitives que le banc mesure vraiment.
# « openssl version » seul ne gardait rien, puisqu'il reussit quelle que soit la
# version. Ici un grep manquant fait echouer la construction.
RUN openssl version \
 && openssl list -kem-algorithms       | grep -q 'ML-KEM-768' \
 && openssl list -signature-algorithms | grep -q 'ML-DSA-65' \
 && openssl list -signature-algorithms | grep -q 'SLH-DSA-SHA2-192f' \
 && openssl list -signature-algorithms | grep -q 'SLH-DSA-SHA2-192s' \
 && echo "primitives post-quantiques presentes"

CMD ["bash"]
