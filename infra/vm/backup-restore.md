# VM backup and restore procedure

These procedures preserve the existing data boundary. The application
database (`matchpoint_app`) and the warehouse database (`matchpoint`) are
backed up and restored separately. Do not restore one over the other.

The commands below are procedures for an approved operator to run on the
Ubuntu VM. They are not executed by this repository preparation. Set
`RUNTIME_ENV_FILE` to the root-owned runtime file and keep the backup directory
on encrypted storage with restricted permissions.

## Preconditions

- Confirm the VM is the approved host and the Compose project is the expected
  deployment.
- Confirm `/etc/matchpoint/matchpoint.env` is owned by `root:root` with mode
  `0600`.
- Create a backup directory owned by root with mode `0700`.
- Do not print, archive, or paste the runtime environment file.
- Record only sanitized command status and backup filenames.

## PostgreSQL backup

Use the existing PostgreSQL superuser environment inside the database
container. The password is never placed in the command arguments or output.

```bash
set -euo pipefail
umask 077
RUNTIME_ENV_FILE=/etc/matchpoint/matchpoint.env
COMPOSE=(docker compose --env-file "$RUNTIME_ENV_FILE" -f /opt/matchpoint/infra/vm/docker-compose.production.yml)
BACKUP_DIR=/var/backups/matchpoint/$(date -u +%Y%m%dT%H%M%SZ)
install -d -m 0700 "$BACKUP_DIR"

"${COMPOSE[@]}" exec -T postgres sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump --format=custom --no-owner --username="$POSTGRES_USER" --dbname="$POSTGRES_DB"' \
  > "$BACKUP_DIR/matchpoint.warehouse.dump"

"${COMPOSE[@]}" exec -T postgres sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump --format=custom --no-owner --username="$POSTGRES_USER" --dbname="$BACKEND_APPLICATION_DB"' \
  > "$BACKUP_DIR/matchpoint_app.application.dump"

sha256sum "$BACKUP_DIR"/*.dump > "$BACKUP_DIR/SHA256SUMS"
chmod 0600 "$BACKUP_DIR"/*
```

The `BACKEND_APPLICATION_DB` value is supplied to the database container by
the production Compose environment. Verify that the two dump files exist and
that their checksums are stored with the backup metadata; do not display dump
contents.

## PostgreSQL restore gate

Restore only into an isolated target first. A production restore is a
destructive operation and requires explicit approval, a maintenance window,
and a fresh pre-restore backup.

```bash
set -euo pipefail
umask 077
RUNTIME_ENV_FILE=/etc/matchpoint/matchpoint.env
COMPOSE=(docker compose --env-file "$RUNTIME_ENV_FILE" -f /opt/matchpoint/infra/vm/docker-compose.production.yml)
BACKUP_DIR=/var/backups/matchpoint/<approved-backup-timestamp>

sha256sum --check "$BACKUP_DIR/SHA256SUMS"
# Stop the API before any approved restore to prevent concurrent writes.
"${COMPOSE[@]}" stop backend

"${COMPOSE[@]}" exec -T postgres sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_restore --exit-on-error --no-owner --username="$POSTGRES_USER" --dbname="$BACKEND_APPLICATION_DB"' \
  < "$BACKUP_DIR/matchpoint_app.application.dump"

"${COMPOSE[@]}" exec -T postgres sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_restore --exit-on-error --no-owner --username="$POSTGRES_USER" --dbname="$POSTGRES_DB"' \
  < "$BACKUP_DIR/matchpoint.warehouse.dump"

"${COMPOSE[@]}" start backend
```

The restore command intentionally omits automatic destructive cleanup. If
objects must be replaced, use a separately reviewed isolated restore or an
explicitly approved database replacement procedure.

## ClickHouse state

ClickHouse is retained as an existing component but is not the authoritative
source for the PostgreSQL application or warehouse databases. Before relying
on analytics data in production, choose and test a version-compatible
ClickHouse backup method (for example, a reviewed backup utility or a
consistent volume snapshot). Do not treat a raw live-volume copy as a valid
backup while ClickHouse is running.

## Validation after restore

Run only sanitized checks:

- container health and restart status;
- `/health` through the reverse proxy;
- `/health/data-freshness` through an approved authenticated test;
- database-isolation acceptance checks;
- checksum and backup-retention verification.

Never log connection strings, credentials, JWTs, authorization headers, dump
contents, or query parameters containing sensitive values.
