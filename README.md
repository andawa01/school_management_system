# School Management System

Backend API and frontend for a school management system.

## Contents

| Path | What it holds |
|---|---|
| `backend/` | FastAPI + SQLAlchemy + Alembic API |
| `frontend/` | React + TypeScript + Vite app |
| `docs/` | Build plan and architecture documents |

Read `docs/BUILD_PLAN.md` for the phase order, `docs/architecture/architecture.md` for the system design, and `docs/RUNBOOK.md` for production deployment, backups, recovery, monitoring, and operations.

## Requirements

- Docker and Docker Compose, or
- Python 3.12 and Node.js 22 for local development

## Run with Docker Compose

```bash
cp .env.example .env      # then set JWT_SECRET_KEY, MFA_SECRET_ENCRYPTION_KEY and POSTGRES_PASSWORD
docker compose up --build
```

| Service | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Backend | http://localhost:8000 |
| PostgreSQL | localhost:5434 |
| Redis | localhost:6381 |

The containers use host ports 5434 and 6381 so they do not clash with a local PostgreSQL or Redis on the default ports.

## Run without Docker

Backend:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env      # set DATABASE_URL, JWT_SECRET_KEY and MFA_SECRET_ENCRYPTION_KEY
alembic upgrade head
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

## Authentication API

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v1/auth/login` | Check the password. Open a session, or return an MFA challenge |
| POST | `/api/v1/auth/mfa/verify` | Send the challenge token and a TOTP or recovery code |
| POST | `/api/v1/auth/mfa/totp/start` | Start TOTP enrollment. Returns the secret and the otpauth URI |
| POST | `/api/v1/auth/mfa/totp/confirm` | Enable TOTP with one code. Returns the recovery codes once |
| GET | `/api/v1/auth/mfa` | Reports whether MFA is enabled for the signed-in user |
| POST | `/api/v1/auth/mfa/disable` | Remove MFA. Needs the password and one code |
| POST | `/api/v1/auth/password-reset/request` | Ask for a reset token. Always answers `202` |
| POST | `/api/v1/auth/password-reset/confirm` | Set a new password with the token |
| POST | `/api/v1/auth/refresh` | Rotate the refresh token and issue a new access token |
| POST | `/api/v1/auth/logout` | Revoke the session and clear the cookies |
| GET | `/api/v1/auth/me` | The signed-in user, with roles and permissions |
| GET | `/api/v1/auth/sessions` | The signed-in user's open sessions |
| DELETE | `/api/v1/auth/sessions/{id}` | Revoke one of your own sessions |
| POST | `/api/v1/users` | Create an account. Needs `users.manage` |
| PATCH | `/api/v1/users/{id}/deactivate` | Deactivate an account. Needs `users.manage` |
| DELETE | `/api/v1/users/{id}/sessions` | Revoke all sessions of a user. Needs `users.manage` |
| GET | `/api/v1/audit-logs` | Read the audit log, newest first. Needs `audit.read` |
| GET | `/api/v1/settings/school` | Read the school profile. Any signed-in user |
| PUT | `/api/v1/settings/school` | Create or update the school profile. Needs `settings.manage` |
| GET | `/api/v1/settings/system` | List known settings with stored values or defaults. Needs `settings.manage` |
| PUT | `/api/v1/settings/system/{key}` | Store one setting. Needs `settings.manage` |
| DELETE | `/api/v1/settings/system/{key}` | Reset one setting to its default. Needs `settings.manage` |

Tokens travel in HttpOnly cookies. The login response also sets a readable `csrf_token` cookie. Every unsafe request (POST, PUT, PATCH, DELETE) must send that value back in the `X-CSRF-Token` header.

SCHOOL_ADMIN accounts must use TOTP. Their first login returns `mfa_enrollment_required` with a challenge token. The client then calls `totp/start` and `totp/confirm`. Other staff can enable MFA in the same way while signed in.

There is no mail service yet. In development the password reset token is written to the backend log with the `password_reset_token_created` message.

## Administration commands

There is no public registration. Accounts are created from the command line.

```bash
cd backend
python -m app.cli seed
python -m app.cli bootstrap-admin --email admin@yourschool.ac.ke
python -m app.cli create-user --email teacher@yourschool.ac.ke --role TEACHER
python -m app.cli deactivate-user --email teacher@yourschool.ac.ke
```

Omit `--password` to type the password without echo. Use `--password-stdin` to pipe it.

- `seed` inserts the five roles and their permission codes. It is safe to run more than once.
- `bootstrap-admin` creates the first SCHOOL_ADMIN account. It works only while no active SCHOOL_ADMIN exists.
- `create-user` creates one account with one role. The password must have at least 12 characters.

## Checks

Backend:

```bash
cd backend
ruff check .
black --check .
mypy app
pytest
```

The backend tests need a PostgreSQL server. They use `TEST_DATABASE_URL` when it is set. Otherwise they use your `DATABASE_URL` with `_test` added to the database name. The test database is created if it does not exist, and its schema is rebuilt for each test session. Point the tests at the Compose database with:

```bash
export TEST_DATABASE_URL=postgresql+asyncpg://school_app:<password>@127.0.0.1:5434/school_management_test
```

Frontend:

```bash
cd frontend
npm run lint
npm run format:check
npm run build
```

Install the git hooks once with `pre-commit install`.

## Production deployment

Production Compose, Caddy configuration and the backup service live under `deploy/`. Start from `.env.production.example`. Full steps, recovery procedures and operational checks are in `docs/RUNBOOK.md`.

Backup commands:

```bash
python -m app.cli backup-run
python -m app.cli restore-test --backup-id <UUID> --tested-by admin@example.com
```

## Branches

`main` holds releases. `develop` holds integration work. Work on `feature/<module>-<short-desc>` or `fix/<short-desc>` and open a pull request into `develop`.
