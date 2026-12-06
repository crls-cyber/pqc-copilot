# ===========================================================================
# Environnement d'execution fige du projet pqc-copilot.
#
# Exigence de science ouverte du sujet (§7) : « Environnement fige : version de
# Python, dependances verrouillees, Dockerfile. » Ce fichier fige l'environnement
# *du projet*. Il ne remplace pas demonstrateur/Dockerfile, qui fige
# l'environnement *OpenSSL 3.5 du demonstrateur TLS* : ce sont deux choses
# distinctes.
#
# LIMITE ASSUMEE, documentee dans AUDIT.md §2 : les cibles qui batissent le
# conteneur du demonstrateur (demo-build, demo-certs, demo-chain) ne peuvent pas
# s'executer DANS cette image, faute de Docker imbrique. Elles supposent Docker
# sur la machine hote. Cette image sert donc a :
#   - rejouer la suite de tests                  : make test
#   - rejouer la couverture                      : make cov
#   - rejouer l'inventaire et son evaluation     : make inventaire
#   - construire l'index RAG et agreger          : make index metrics
#
# Construction :
#   docker build -t pqc-copilot .
# Utilisation :
#   docker run --rm pqc-copilot                      # make test
#   docker run --rm pqc-copilot make inventaire
# ===========================================================================

# Meme base que la machine de developpement : Debian 13 « Trixie », qui fournit
# OpenSSL 3.5, requis par les primitives post-quantiques.
# NOTE : le tag n'est pas epingle par empreinte. C'est une limite connue,
# declaree dans AUDIT.md §9 et partagee avec demonstrateur/Dockerfile.
FROM debian:trixie-slim

# ca-certificates : telechargement du corpus de standards et de uv
# curl            : installation de uv
# git             : capturer_environnement.py releve le commit courant
# make            : point d'entree de toutes les cibles
# openssl         : version 3.5, primitives post-quantiques
# openssh-client  : inventaire SSH et releve de version dans l'environnement
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ca-certificates \
      curl \
      git \
      make \
      openssh-client \
      openssl \
 && rm -rf /var/lib/apt/lists/* \
 && openssl version

# uv fige a la version utilisee par le projet (voir JOURNAL_Lot0_Socle.md).
# Le script officiel a ete inspecte avant adoption ; la version est explicite
# plutot que « latest », pour que l'image reste reproductible.
ENV UV_INSTALL_DIR=/usr/local/bin \
    UV_NO_PROGRESS=1
RUN curl -LsSf https://astral.sh/uv/0.13.8/install.sh | sh \
 && uv --version

WORKDIR /projet

# Couche de dependances, isolee pour que le cache survive aux changements de
# code. uv lit .python-version et telecharge lui-meme Python 3.12 : l'image ne
# depend donc pas du Python de la distribution.
COPY pyproject.toml uv.lock .python-version README.md ./
COPY src/ ./src/
RUN uv sync --locked \
 && uv run python --version

# Le reste du projet : Makefile, scripts, donnees, tests, configuration.
COPY . .

# L'environnement est pret ; par defaut on prouve que la suite de tests passe.
CMD ["make", "test"]
