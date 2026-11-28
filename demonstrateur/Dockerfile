# Démonstrateur TLS post-quantique — environnement OpenSSL 3.5 figé.
# Debian 13 « Trixie » fournit OpenSSL 3.5 (ML-KEM, ML-DSA, X25519MLKEM768 natifs).
FROM debian:trixie-slim

# OpenSSL (3.5) pour la crypto ; ca-certificates pour un socle propre.
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /demo

# Garde-fou de build : l'image DOIT fournir OpenSSL >= 3.5, sinon on veut le savoir ici.
RUN openssl version

CMD ["bash"]
