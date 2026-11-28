#!/usr/bin/env bash
# Sauvegarde chiffrée de la base de facturation.
set -euo pipefail

BACKUP_DIR=/var/backups/billing
RECIPIENT="backup@billing.example"   # clé OpenPGP RSA-3072
STAMP=$(date +%Y%m%d)

pg_dump billing > "${BACKUP_DIR}/billing-${STAMP}.sql"

# Chiffrement OpenPGP : clé destinataire RSA-3072, chiffrement de session AES-256.
gpg --encrypt \
    --recipient "${RECIPIENT}" \
    --cipher-algo AES256 \
    --output "${BACKUP_DIR}/billing-${STAMP}.sql.gpg" \
    "${BACKUP_DIR}/billing-${STAMP}.sql"

rm -f "${BACKUP_DIR}/billing-${STAMP}.sql"
