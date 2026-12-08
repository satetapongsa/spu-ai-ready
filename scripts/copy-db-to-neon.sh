#!/usr/bin/env bash
# Copy every table from the current PostgreSQL (Render) into an empty Neon database.
#
#   SOURCE_DATABASE_URL='postgresql://...render.com/spu' \
#   NEON_DATABASE_URL='postgresql://...neon.tech/neondb?sslmode=require' \
#   bash scripts/copy-db-to-neon.sh
#
# Needs only Docker (pg_dump and pg_restore run in the postgres:17 image, new enough for both servers).
# Use Neon's direct host (without "-pooler") for the copy. The URLs carry passwords: they are passed to the
# container as environment variables, never written to disk or printed.
set -euo pipefail

: "${SOURCE_DATABASE_URL:?set SOURCE_DATABASE_URL (Render > spu-db > Connect > External Database URL)}"
: "${NEON_DATABASE_URL:?set NEON_DATABASE_URL (Neon > Connection string, direct connection)}"
case "$NEON_DATABASE_URL" in *-pooler.*) echo "use the direct Neon host (without -pooler) for the copy" >&2; exit 1;; esac

docker run --rm -e SRC="$SOURCE_DATABASE_URL" -e DST="$NEON_DATABASE_URL" postgres:17 bash -ceu '
  psql "$DST" -v ON_ERROR_STOP=1 -qc "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS pg_trgm;"
  if [ "$(psql "$DST" -Atc "SELECT count(*) FROM information_schema.tables WHERE table_schema = '\''public'\''")" != "0" ]; then
    echo "Neon database is not empty: create a new branch or database first" >&2; exit 1
  fi
  echo "dumping source ..."
  pg_dump "$SRC" --format=custom --no-owner --no-privileges --no-comments --exclude-table-data=rate_limits -f /tmp/spu.dump
  echo "restoring into Neon ..."
  pg_restore --no-owner --no-privileges -d "$DST" /tmp/spu.dump || echo "pg_restore reported warnings above; check the row counts below"
  for t in users applications programs assessments application_documents alembic_version; do
    printf "%-24s %s\n" "$t" "$(psql "$DST" -Atc "SELECT count(*) FROM $t" 2>/dev/null || echo missing)"
  done
'
echo "done: point DATABASE_URL of spu-web, spu-mcp and spu-mcp-applicant at Neon (see docs/database-neon.md)"
