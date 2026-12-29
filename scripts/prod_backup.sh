#!/usr/bin/env bash
# Non-destructive PostgreSQL backup helper for docker-compose.prod.yml
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/gamut_pg_${STAMP}.dump"

docker compose --env-file .env -f docker-compose.prod.yml exec -T postgres \
  pg_dump -U "${POSTGRES_USER:-gamut}" -d "${POSTGRES_DB:-gamut}" -Fc > "$OUT_FILE"

sha256sum "$OUT_FILE" > "${OUT_FILE}.sha256"
echo "Backup created: $OUT_FILE"
