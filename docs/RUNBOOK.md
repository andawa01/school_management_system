# Operations Runbook

This runbook covers the production deployment, backup and restore, monitoring, security checks, and performance review for the School Management System.

Use `docs/BUILD_PLAN.md` for phase status and `docs/architecture/architecture.md` for the approved design.

---

## 1. Production layout

`deploy/docker-compose.prod.yml` starts these services:

| Service | Purpose |
|---|---|
| `postgres` | PostgreSQL 16 database. No host port is published. |
| `redis` | ARQ queue and temporary data. No host port is published. |
| `migrate` | One-shot job that runs `alembic upgrade head`. |
| `api` | Gunicorn with Uvicorn workers behind Caddy. |
| `worker` | ARQ worker for notifications, report exports and expiry. |
| `backup` | Runs `python -m app.cli backup-run` every 24 hours. |
| `caddy` | HTTPS, serves the built frontend, and proxies `/api/*` and `/health`. |

The production image contains PostgreSQL 16 client tools and GPG for backups.

---

## 2. First deployment

### 2.1 Server requirements

- A Linux server with Docker Engine and Docker Compose v2.
- DNS records for the school domain pointing at the server.
- Firewall open on ports `80` and `443` only. Do not expose `8000`, `5432` or `6379`.
- A private S3-compatible bucket for documents and a second bucket or prefix for backups.
- Separate access keys for documents and backups.

### 2.2 Create secrets

```bash
cp .env.production.example .env.production
chmod 600 .env.production
```

Fill in every value in `.env.production`. Requirements enforced by the API when `APP_ENV=production`:

- `DEBUG=false`
- `COOKIE_SECURE=true`
- `CORS_ORIGINS` contains only explicit `https://` origins, with no `localhost` or `*`
- `FRONTEND_URL` is an explicit `https://` address, used to build password reset links
- `RESEND_API_KEY` is set and `EMAIL_FROM` uses a verified sender address
- `JWT_SECRET_KEY` is at least 32 characters and is not a placeholder
- `MFA_SECRET_ENCRYPTION_KEY` is a generated Fernet key
- S3 document storage with bucket and credentials is set
- `BACKUP_GPG_RECIPIENT`, `BACKUP_S3_BUCKET`, and `BACKUP_DB_USER` with `BACKUP_DB_PASSWORD` are set

Generate secrets with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Password reset emails use [Resend](https://resend.com). Create an API key at <https://resend.com/api-keys>, verify your sending domain in Resend, then set `RESEND_API_KEY`, `EMAIL_FROM` (for example `Pinecrest Academy <no-reply@your-domain>`), and `FRONTEND_URL` in `.env.production`. In development, leave `RESEND_API_KEY` empty: with `DEBUG=true`, the reset link is written to the API log instead.

Keep `.env.production` out of git. The repository ignores `.env.*` except the example files.

### 2.3 Prepare the backup encryption key

The backup container needs only the public key. Keep the private key offline and use it only for restore drills and recovery.

On a secure admin machine:

```bash
gpg --batch --passphrase '' --quick-generate-key "School Backups <backup@school.example.com>" default default never
gpg --armor --export backup@school.example.com > backup-public.asc
gpg --armor --export-secret-keys backup@school.example.com > backup-secret.asc
```

Store `backup-secret.asc` encrypted in an offline safe or password manager. Never put it in the repository or on the application server permanently.

On the server:

```bash
mkdir -p deploy/secrets/gnupg
chmod 700 deploy/secrets/gnupg
GNUPGHOME="$PWD/deploy/secrets/gnupg" gpg --import /path/to/backup-public.asc
```

Confirm that `BACKUP_GPG_RECIPIENT` matches the key email.

### 2.4 Start the stack

```bash
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production up -d --build
```

The `migrate` service runs once before `api` and `worker` start. Check status:

```bash
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production ps
```

All services should be healthy or running. `migrate` should show `Exited (0)`.

### 2.5 Seed and create the first administrator

```bash
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production exec api python -m app.cli seed
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production exec -it api python -m app.cli bootstrap-admin --email admin@school.example.com
```

Create other staff accounts with `create-user --email <email> --role <ROLE>`.

### 2.6 Verify the deployment

```bash
curl -fsS https://school.example.com/health
curl -fsS https://school.example.com/api/v1/health
```

Then open the frontend in a browser, log in, complete MFA setup for the SCHOOL_ADMIN, and check one critical workflow from each active module.

The `backup_user` database role is created by `deploy/postgres/init/01-backup-role.sh` when the PostgreSQL volume is first initialized. It has `pg_read_all_data` and connect access. The API keeps using the main application role; only `pg_dump` uses `backup_user`.

---

## 3. Migrations

- Migrations run only through the `migrate` service. Do not run them in the API startup path.
- To apply new migrations after deploying new code:
  ```bash
  docker compose -f deploy/docker-compose.prod.yml --env-file .env.production up -d --build
  ```
  Compose starts `migrate` before `api` and `worker`.
- To run migrations manually:
  ```bash
  docker compose -f deploy/docker-compose.prod.yml --env-file .env.production run --rm migrate
  ```
- Take a fresh backup before a migration that changes or removes data.
- Test downgrade only when the migration is safe to reverse. Restore from backup for risky rollbacks.

---

## 4. Backups and recovery

### 4.1 How backups work

- The `backup` service runs `python -m app.cli backup-run` at startup and then every `BACKUP_INTERVAL_SECONDS` seconds (default 86400).
- `backup-run` calls `pg_dump --format=custom --no-owner --no-privileges` using the separate `backup_user` credentials.
- The dump is encrypted with GPG for `BACKUP_GPG_RECIPIENT`.
- The encrypted file is stored locally in the `backup_data` volume (`/backups`) and uploaded to `s3://$BACKUP_S3_BUCKET/$BACKUP_S3_PREFIX/`.
- The SHA-256 checksum and file size are stored in `backup_records`. The upload size is checked after upload.
- After a successful run, local and S3 artifacts older than `BACKUP_RETENTION_DAYS` (default 30) are removed. Records stay in the database for history.
- Each run writes audit events with entity type `backup_record`.

Manual commands:

```bash
# Run one backup now
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production exec backup python -m app.cli backup-run

# List recent records
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production exec backup python -m app.cli list-backups

# List recent restore tests
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production exec backup python -m app.cli list-restore-tests
```

### 4.2 Retention and targets

| Item | Policy |
|---|---|
| Daily backup schedule | Every 24 hours (configurable with `BACKUP_INTERVAL_SECONDS`) |
| Backup file retention | 30 days by default in local volume and backup bucket; change `BACKUP_RETENTION_DAYS` to match school policy |
| Backup records and restore test records | Kept in PostgreSQL as operational history |
| Recovery Point Objective (RPO) | Up to 24 hours with the default daily schedule; change the interval if the school needs less data loss |
| Recovery Time Objective (RTO) | Target 4 hours for the single-school deployment; measure real time during each restore drill |
| Encryption | GPG public-key encryption; private key kept offline |
| Off-site copy | Separate private S3-compatible bucket or prefix and separate credentials |

If the school needs a shorter RPO, increase the backup frequency and verify the backup bucket lifecycle rules match `BACKUP_RETENTION_DAYS`.

### 4.3 Restore drill

Run a restore drill at least quarterly and after major schema changes. The drill restores into a temporary database whose name ends with `_restore_test`, verifies the table count, drops the temporary database, and writes a `restore_test_records` row.

1. Bring the private key to the server temporarily in a protected directory:

   ```bash
   mkdir -p /root/gnupg-restore
   chmod 700 /root/gnupg-restore
   GNUPGHOME=/root/gnupg-restore gpg --import /path/to/backup-secret.asc
   ```

2. Find a completed backup ID with `list-backups`.

3. Run the restore test:

   ```bash
   docker compose -f deploy/docker-compose.prod.yml --env-file .env.production run --rm --no-deps \
     -e BACKUP_GPG_HOME=/gnupg-restore \
     -v /root/gnupg-restore:/gnupg-restore:ro \
     backup python -m app.cli restore-test \
       --backup-id <BACKUP_UUID> \
       --target-database school_management_restore_test \
       --tested-by admin@school.example.com \
       --notes "Quarterly restore drill; record elapsed minutes here"
   ```

   The command downloads the artifact from S3 when `storage_location` starts with `s3://`, checks the SHA-256 checksum, decrypts with GPG, restores with `pg_restore`, and verifies that tables exist. A failed test writes `FAILED` and exits non-zero.

4. Remove the temporary private key when finished:

   ```bash
   rm -rf /root/gnupg-restore
   ```

5. Check the result with `list-restore-tests`. Confirm the tested backup ID, status `PASSED`, and notes.

### 4.4 Full production recovery

Use this when the live database is lost or corrupted and a restore to production is required.

1. Stop application writes:
   ```bash
   docker compose -f deploy/docker-compose.prod.yml --env-file .env.production stop api worker backup
   ```
2. Put the private key in `/root/gnupg-restore` as in the restore drill.
3. Identify the newest `COMPLETED` backup from `backup_records` or `list-backups`.
4. Restore into the live database with a one-off backup container. This bypasses the `restore-test` target-name guard, so confirm the backup ID and database name first and take a copy of the current database if it is still reachable.
   ```bash
   docker compose -f deploy/docker-compose.prod.yml --env-file .env.production run --rm --no-deps \
     -e BACKUP_GPG_HOME=/gnupg-restore \
     -v /root/gnupg-restore:/gnupg-restore:ro \
     -e PGHOST=postgres \
     -e PGUSER=school_app \
     -e PGPASSWORD="$POSTGRES_PASSWORD" \
     -e PGDATABASE=school_management \
     backup sh -c '
       set -eu
       artifact="/backups/school_management_<timestamp>.dump.gpg"
       gpg --batch --yes --output /tmp/restore.dump --decrypt "$artifact"
       pg_restore --clean --if-exists --no-owner --no-privileges --exit-on-error \
         --dbname "$PGDATABASE" /tmp/restore.dump
       rm -f /tmp/restore.dump
     '
   ```
   If the backup is in S3 only, download it to the backup volume first or use the S3 console/CLI to copy the object into `/backups` inside the volume.
5. Run `alembic upgrade head` only if the backup is older than the current schema:
   ```bash
   docker compose -f deploy/docker-compose.prod.yml --env-file .env.production run --rm migrate
   ```
6. Start the application again:
   ```bash
   docker compose -f deploy/docker-compose.prod.yml --env-file .env.production up -d
   ```
7. Verify `/health`, `/api/v1/health`, login with MFA, student records, finance balances, attendance, and report generation.
8. Record a restore test row if the recovery drill did not already create one. Rotate credentials if the cause was a security incident. Keep the private key offline again.

---

## 5. Monitoring and alerting

The application exposes:

- `GET /health` — liveness. Does not touch the database.
- `GET /api/v1/health` — readiness. Checks that PostgreSQL answers.

Compose health checks cover `postgres`, `redis`, `api`, and the `migrate` completion. Configure the following alerts in the school's external uptime or log monitoring service:

| Signal | Suggested alert |
|---|---|
| `/health` fails for 2 minutes | Page on-call / restart the API service |
| `/api/v1/health` fails for 2 minutes | Check PostgreSQL, disk, and connection pool |
| API HTTP 5xx rate above 1% for 5 minutes | Investigate API logs by `request_id` |
| API p95 latency above the school target for 10 minutes | Check database, Redis, and resource use |
| Disk or volume usage above 80% | Free space; check backup and log growth |
| No `COMPLETED` backup in 26 hours | Check the `backup` service and credentials |
| A `FAILED` backup or `FAILED` restore test exists | Run a backup or restore drill and fix the cause |
| Failed notification outbox or report export messages in logs | Check worker logs and Redis |
| Repeated `auth.login_failed` or `auth.login_failed` throttling | Review audit logs and block abusive addresses at the proxy/firewall |
| Container restart count increases | Inspect `docker compose logs` |

Structured logging:

- API and worker logs are one JSON object per line on stdout.
- API logs include `request_id`, `method`, `path`, `status_code`, and `duration_ms`.
- Request bodies, query strings, passwords, tokens, cookies, and secrets are not logged. Sensitive JSON fields are redacted by `app/core/logging.py`.
- Caddy access logs are JSON on stdout.
- Ship container logs to the school's centralized log or error service. Logs must not contain secrets or unnecessary personal data.

Check recent backup status from SQL:

```bash
docker compose -f deploy/docker-compose.prod.yml --env-file .env.production exec -T postgres \
  sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT status, count(*) FROM backup_records WHERE created_at > now() - interval '\''2 days'\'' GROUP BY status;"'
```

---

## 6. Security review notes

Verified controls in code and tests:

- Authentication and RBAC: Argon2id passwords, HttpOnly cookies, short access tokens, rotating refresh tokens, session revocation, permission checks on endpoints.
- SCHOOL_ADMIN MFA enforcement: first login returns `mfa_enrollment_required` until TOTP is confirmed; recovery codes are hashed and single-use.
- Session revocation: logout, password reset, deactivation, and administrator revocation invalidate sessions.
- CSRF and CORS: double-submit CSRF cookie/header check plus Origin/Referer allowlist check on unsafe cookie-authenticated requests; explicit CORS allowlist. Production settings reject unsafe configuration at startup.
- Rate limiting: email and IP login throttling using `login_attempts`, with a composite `(ip_address, attempted_at)` index added in P12. General Redis request rate limiting is not implemented.
- Uploads and downloads: allowed MIME allowlist, file size limit, safe storage keys, content-signature checks for PDF/JPEG/PNG/DOCX, authorized downloads, and audit events for download.
- Sensitive data redaction: JSON log formatter redacts sensitive keys; production rejects `DEBUG=true`; password reset token logging is development-only.
- Dependency audits: `pip-audit -r requirements.txt` and `npm audit --omit=dev --audit-level=high` are in CI. P12 upgraded WeasyPrint to 70.0 to resolve reported advisories; both audits passed on 20 December 2026.
- Audit log access: `GET /api/v1/audit-logs` needs `audit.read`; `audit_logs` blocks UPDATE and DELETE with a database trigger.
- Security headers: API sends `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, a CSP for non-doc routes, and HSTS when secure cookies are enabled. Caddy sends equivalent headers for the frontend.
- Request IDs: every API response has `X-Request-ID`; invalid client values are replaced.

Remaining limits to address before a full privacy sign-off:

- Malware scanning for uploaded documents is not integrated.
- General per-request Redis rate limiting is not implemented; login throttling covers the main credential attack path.
- Privacy and retention review against the Kenya Data Protection Act, 2019 is a school/legal task, not automated here.

---

## 7. Database and performance review

Settings in `backend/app/core/config.py`:

- `DATABASE_POOL_SIZE` default 10
- `DATABASE_MAX_OVERFLOW` default 20
- `DATABASE_POOL_TIMEOUT` default 30 seconds
- `DATABASE_POOL_RECYCLE_SECONDS` default 1800

Tune these only after measuring on staging with the real worker count (`API_WORKERS`). Each API worker and the ARQ worker has its own pool, so keep total connections below the PostgreSQL limit.

Index review:

- Email lookup uses the case-insensitive unique index `uq_users_email_lower`.
- Login throttling by email and timestamp is covered by `ix_login_attempts_email_attempted_at`.
- P12 added `ix_login_attempts_ip_address_attempted_at` for IP throttling.
- Audit entity lookups use `ix_audit_logs_entity`.
- A review found 39 foreign-key columns without a leading index. Most are actor/audit reference columns such as `recorded_by` and `created_by` that are not used as filters in list queries. They were left unchanged to avoid write overhead. Recheck with `EXPLAIN ANALYZE` on production-sized data before adding more indexes.

`EXPLAIN ANALYZE` smoke checks on the development database (75 tables, small data):

- `users` email lookup uses `Index Scan using uq_users_email_lower`.
- Login-attempt, audit, and report export filters on the small development tables chose sequential scans and sorts because the tables have few rows. Index usefulness must be confirmed on staging data.

Transaction and locking behavior:

- Existing `with_for_update` locks protect invoice, payment, refund, assessment, result, enrollment, attendance, announcement, academic event, and report export transitions.
- Timetable writes use a transaction-scoped advisory lock.
- Refresh-token rotation locks token and session rows.
- Service tests cover the state transitions and concurrency guards.

N+1 review:

- List and detail services use explicit `select` queries with joins or eager loading where related rows are returned. No blocking N+1 pattern was found in the reviewed report, dashboard, document, finance, and enrollment paths.

Load test:

- Tool: `backend/scripts/load_test.py`.
- Local smoke result on 20 December 2026, single Uvicorn process, local PostgreSQL, 50 concurrent requests:
  - `GET /health`, 1000 requests, 0 errors: ~83 requests/second, p95 ~1.6 seconds.
  - `GET /api/v1/health`, 1000 requests, 0 errors: ~78 requests/second, p95 ~1.7 seconds.
- A 20-concurrency run gave ~107-124 requests/second with p95 ~0.5 seconds.
- This is a local smoke check, not a production capacity proof. Run larger tests on staging with production settings and worker counts before setting expectations for 5,000-10,000 concurrent users.

---

## 8. Data retention and archival

| Data | Policy |
|---|---|
| Report exports | Marked `EXPIRED` after `REPORT_EXPORT_EXPIRY_HOURS` (default 72 hours); worker removes the stored file |
| Backup artifacts | Removed from local volume and S3 bucket after `BACKUP_RETENTION_DAYS` (default 30 days) |
| `backup_records` and `restore_test_records` | Retain as operational history; they stay small and can be archived when school policy requires |
| `login_attempts` | Reviewed for 90-day retention; automatic purge not implemented yet |
| `audit_logs` | Append-only; preserve per school/legal policy. Archival to cold storage is not automated yet |
| Financial and academic records | Preserve per school/legal policy; do not delete financial or published academic history |
| Student and staff documents | Keep while the record is active; delete through the authorized workflow when allowed |

Review these policies with the school before production use. Do not add automatic deletion jobs for legal or financial records without written policy approval.

---

## 9. Rollback and incident checklist

1. Stop public traffic or roll back Caddy/API to the previous image tag.
2. If schema or data was damaged, restore the latest verified backup using Section 4.4.
3. If credentials or tokens may be exposed, rotate `JWT_SECRET_KEY`, S3 keys, database passwords, and the backup encryption key, then restart services.
4. Review `audit_logs` and container logs with the correct `request_id`.
5. Record the incident, actions, and follow-up fixes in the school operations log.
