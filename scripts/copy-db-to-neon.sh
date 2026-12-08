#!/usr/bin/env bash
# Copy every table from the current PostgreSQL (Render) into Neon.
#
#   SOURCE_DATABASE_URL='postgresql://...render.com/spu' \
#   NEON_DATABASE_URL='postgresql://...neon.tech/neondb?sslmode=require' \
#   bash scripts/copy-db-to-neon.sh
#
# Neon must be empty, unless REPLACE_NEON=yes: then the current Neon data is first saved to
# ~/spu-neon-backup-<time>.dump (outside the repo: it holds personal data) and Neon's public schema is replaced.
# Restart spu-web afterwards: it runs the migrations at start, so an older copied schema is upgraded.
#
# Needs only Docker. pg_dump and pg_restore run in the postgres:18 image: pg_dump must be at least as new as both
# servers (Neon runs PostgreSQL 18).
# Use Neon's direct host (without "-pooler") for the copy. The URLs carry passwords: they are passed to the
# container as environment variables, never written to disk or printed.
set -euo pipefail

: "${SOURCE_DATABASE_URL:?set SOURCE_DATABASE_URL (Render > spu-db > Connect > External Database URL)}"
: "${NEON_DATABASE_URL:?set NEON_DATABASE_URL (Neon > Connection string, direct connection)}"
case "$NEON_DATABASE_URL" in *-pooler.*) echo "use the direct Neon host (without -pooler) for the copy" >&2; exit 1;; esac

BACKUP_NAME="spu-neon-backup-$(date +%Y%m%d-%H%M%S).dump"
MSYS_NO_PATHCONV=1 docker run --rm -e SRC="$SOURCE_DATABASE_URL" -e DST="$NEON_DATABASE_URL" \
  -e REPLACE="${REPLACE_NEON:-no}" -e BACKUP="/backup/$BACKUP_NAME" -v "$HOME:/backup" postgres:18 bash -ceu '
  psql "$SRC" -Atqc "SELECT 1" >/dev/null || { echo "cannot reach the source database (Render > spu-db > Access Control)" >&2; exit 1; }
  if [ "$(psql "$DST" -Atc "SELECT count(*) FROM information_schema.tables WHERE table_schema = '\''public'\''")" != "0" ]; then
    if [ "$REPLACE" != "yes" ]; then
      echo "Neon database is not empty: run again with REPLACE_NEON=yes to back it up and replace it" >&2; exit 1
    fi
    echo "backing up current Neon data to ~/$(basename "$BACKUP") ..."
    pg_dump "$DST" --format=custom --no-owner --no-privileges -f "$BACKUP"
    echo "replacing Neon public schema ..."
    psql "$DST" -v ON_ERROR_STOP=1 -qc "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
  fi
  psql "$DST" -v ON_ERROR_STOP=1 -qc "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS pg_trgm;"
  echo "dumping source ..."
  pg_dump "$SRC" --format=custom --no-owner --no-privileges --no-comments --exclude-table-data=rate_limits -f /tmp/spu.dump
  echo "restoring into Neon ..."
  pg_restore --no-owner --no-privileges -d "$DST" /tmp/spu.dump || echo "pg_restore reported warnings above; check the row counts below"
  for t in users applications programs assessments application_documents alembic_version; do
    printf "%-24s %s\n" "$t" "$(psql "$DST" -Atc "SELECT count(*) FROM $t" 2>/dev/null || echo missing)"
  done
'
echo "done: restart spu-web on Render (it upgrades the schema), then check /readyz"
