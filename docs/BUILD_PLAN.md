# School Management System — Build Plan

> **Status:** Build Plan v2.0 — Approved Design  
> **Companion:** `docs/architecture/architecture.md`  
> **Purpose:** Single source of truth for what we build, in what order, and how we ship it.  
> **Progress:** P0 to P11 complete. P12 in progress (PR 1 of 1). F0, F1, F2, F3, F4, F5 and F6 merged. F7 in progress on `feature/frontend-finance`.
> **Last updated:** 22 December 2026

**How to read the checkboxes:** `[x]` means done and merged into `develop`. `[ ]` means not done. A tick with a note means done with the stated limit.

---

# 0. Working Agreement

## 0.1 Branching model — GitFlow-lite

| Branch | Purpose | Merges into |
|---|---|---|
| `main` | Production releases | — |
| `develop` | Integration branch; deployable to staging | `main` through release PR |
| `feature/<module>-<short-desc>` | One feature or logical module | `develop` |
| `fix/<short-desc>` | Bug fixes | `develop` |
| `hotfix/<short-desc>` | Production emergency | `main` and `develop` |

## 0.2 Rules

1. Never commit directly to `main` or `develop`.
2. One feature branch represents one logical unit of work.
3. Every feature branch creates a pull request.
4. Every PR targets `develop` and is squash-merged.
5. Every PR must pass CI before merging.
6. Every PR updates the checklist in this file.
7. Every PR updates architecture documentation if system behavior or design changes.
8. Database changes require Alembic migrations.
9. Migrations must be tested on both upgrade and downgrade where rollback is safe.
10. Never commit secrets or real student personal data.

## 0.3 Commit convention

Use Conventional Commits:

```text
<type>(<scope>): <subject>
```

Types:

```text
feat | fix | chore | docs | refactor | test | perf | ci
```

Scopes:

```text
auth | users | academics | students | staff | enrollment |
timetable | attendance | assessments | results | finance |
notifications | documents | reports | audit | infra | frontend | api
```

Examples:

```text
feat(auth): add jwt login with rotating refresh cookies
feat(students): add student CRUD endpoints
test(finance): cover payment allocation and refund calculations
chore(infra): bootstrap docker compose and CI
```

## 0.4 Pull request template

```markdown
## What
What does this PR deliver?

## Why
Which build-plan phase or requirement does it satisfy?

Phase:
Issue:

## How to test
Exact steps to reproduce and verify the change.

## Checklist
- [ ] Follows architecture.md
- [ ] Alembic migration included where required
- [ ] Migration upgrade and downgrade tested
- [ ] Unit and integration tests added
- [ ] No secrets or unnecessary PII in code/logs
- [ ] API documentation updated
- [ ] BUILD_PLAN.md checklist updated
- [ ] Frontend types regenerated if API changed
```

## 0.5 Definition of Done

A module is complete when:

- [ ] SQLAlchemy models and Alembic migration are implemented.
- [ ] Database constraints and indexes are included.
- [ ] Pydantic schemas are implemented.
- [ ] Service layer contains business rules.
- [ ] API routers include pagination, filtering and authorization.
- [ ] Unit and integration tests pass.
- [ ] Audit records are written for required mutations.
- [ ] Seed data is updated where necessary.
- [ ] Frontend workflow is implemented when included in the phase.
- [ ] API documentation is updated.
- [ ] Architecture documentation is updated if needed.
- [ ] CI is green.
- [ ] PR is merged to `develop`.

---

# 1. Phase Overview

| Phase | Focus | Main deliverables | Exit criteria |
|---|---|---|---|
| P0 | Foundation | Repository, Docker, CI, tooling | Development services start and CI passes |
| P1 | Core database | SQLAlchemy, Alembic, PostgreSQL, shared infrastructure | Migrations and health endpoint work |
| P2 | Identity and security | Users, roles, permissions, sessions, MFA, audit | Secure authentication loop passes |
| P3 | School and academics | Settings, years, terms, grades, classes, subjects, rooms | Academic structure can be configured |
| P4 | People management | Students, guardians, staff, documents | Records and relationships work |
| P5 | Enrollment | Enrollments, placements, promotion and transfers | Historical class placement is preserved |
| P6 | Timetable | Teacher assignments, rooms and timetable slots | Conflicts are prevented |
| P7 | Attendance | Full-day sessions, records and corrections | Attendance workflow is complete |
| P8 | Assessments and results | Assessments, grading, submission and publication | Published results and report data are correct |
| P9 | Finance | Fee structures, invoices, payments, allocations and reversals | Balances reconcile correctly |
| P10 | Communications | In-app notifications, announcements and outbox | Reliable staff notifications work |
| P11 | Documents and reports | File storage, exports, reports and dashboards | Authorized reports can be generated |
| P12 | Hardening and deployment | Security, backup, monitoring, load tests | Production readiness demonstrated |

Frontend work is integrated into each business phase. A minimal login interface is implemented during P2 to validate the authentication flow early.

---

# 2. Backend Implementation Phases

Each phase is developed on a feature branch, reviewed through a PR and merged into `develop`.

## PHASE P0 — Foundation

**Branch:** `feature/infra-foundation`

### Tasks

- [x] Initialize monorepo.
- [x] Create `README.md`, `.gitignore`, `.editorconfig` and license. _(License file still to be chosen and added.)_
- [x] Create `docs/architecture/architecture.md`.
- [x] Create `docs/BUILD_PLAN.md`.
- [x] Create `.env.example`.
- [x] Configure Docker Compose:
  - PostgreSQL 16.
  - Redis 7.
  - Backend API.
  - Background worker.
  - Frontend development service.
- [x] Create backend `pyproject.toml`.
- [x] Configure Ruff, Black, mypy, Pytest and pytest-asyncio.
- [x] Configure frontend Vite, React, TypeScript, ESLint and Prettier.
- [x] Configure pre-commit checks.
- [x] Configure GitHub Actions CI.
- [x] Create pull request template.
- [x] Create `main` and `develop` branches.
- [x] Configure environment-variable validation. _(Required `DATABASE_URL` and `JWT_SECRET_KEY` in Pydantic settings.)_

### PR

`chore(infra): bootstrap monorepo with docker, ci and tooling`

### Exit criteria

- `docker compose up` starts the development services.
- PostgreSQL and Redis health checks pass.
- Backend and frontend start.
- CI passes on the initial application.

---

## PHASE P1 — Core Database and Backend Infrastructure

**Branch:** `feature/core-db-setup`

### Tasks

- [x] Implement Pydantic settings.
- [x] Implement structured JSON logging.
- [x] Implement application exception hierarchy. _(RFC 9457 Problem Details responses.)_
- [x] Configure asynchronous SQLAlchemy engine.
- [x] Implement database session dependency.
- [x] Create declarative SQLAlchemy base.
- [x] Use UUID primary keys.
- [x] Use UTC `TIMESTAMPTZ` timestamps.
- [x] Do not introduce universal `deleted_at`.
- [x] Initialize Alembic.
- [x] Configure Alembic metadata discovery.
- [x] Implement application factory.
- [x] Implement `/health` endpoint. _(Liveness at `/health`, readiness with database check at `/api/v1/health`.)_
- [x] Configure `/api/v1`.
- [x] Configure CORS.
- [x] Create integration-test database fixtures.
- [x] Create baseline migration.
- [x] Add database connectivity tests.

### PR

`feat(infra): add app factory, async database session and alembic baseline`

### Exit criteria

- `GET /health` returns HTTP 200.
- Database connectivity works.
- Alembic upgrade succeeds.
- Tests run against PostgreSQL.

---

## PHASE P2 — Identity, Authentication, Permissions and Audit

**Branch:** `feature/auth-identity`

Split into manageable sub-PRs.

### P2.1 — People and user identity

- [x] Create `people`.
- [x] Create `users`.
- [x] Enforce unique person-to-user relationship.
- [x] Enforce case-insensitive unique email.
- [x] Create `roles`.
- [x] Create `permissions`.
- [x] Create `user_role_assignments`.
- [x] Create `role_permissions`.
- [x] Seed the five approved Version 1 roles:
  - SCHOOL_ADMIN
  - HEAD_TEACHER
  - TEACHER
  - ACCOUNTANT
  - RECEPTIONIST
- [x] Seed initial permission codes.
- [x] Implement administrator-managed user creation and deactivation. _(Command line for now. API endpoints follow in P2.2.)_
- [x] Implement secure one-time initial SCHOOL_ADMIN bootstrap.
- [x] Ensure there is no public registration.

### P2.2 — Authentication and sessions

- [x] Implement Argon2id password hashing. _(`app/core/security.py`, via `pwdlib`.)_
- [x] Implement `user_sessions`. _(Model and migration only. Endpoints open.)_
- [x] Implement `refresh_tokens`. _(Model and migration only. Endpoints open.)_
- [x] Implement login and logout. _(`POST /api/v1/auth/login`, `POST /api/v1/auth/logout`.)_
- [x] Implement access-token cookies. _(HttpOnly cookies for access and refresh tokens.)_
- [x] Implement rotating refresh tokens. _(`POST /api/v1/auth/refresh`, with tests.)_
- [x] Implement refresh-token reuse detection. _(Reuse revokes the session. Tested.)_
- [x] Implement server-side session revocation. _(`GET /auth/sessions`, `DELETE /auth/sessions/{id}`.)_
- [x] Implement `GET /auth/me`.
- [x] Implement password-reset tokens. _(`POST /auth/password-reset/request` and `/confirm`. Hashed, single-use, 30 minute expiry. Mail delivery is not built yet, so the link is logged in development.)_
- [x] Implement login attempt tracking. _(`login_attempts` table.)_
- [ ] Implement rate limiting. _(Login throttling after repeated failures is in place. General Redis rate limiting is still open.)_
- [x] Implement CSRF protection. _(Double-submit cookie, required on unsafe requests.)_
- [x] Implement configurable inactivity expiry. _(`SESSION_INACTIVITY_MINUTES`.)_
- [x] Implement administrator session revocation. _(`DELETE /users/{id}/sessions`, needs `users.manage`.)_
- [x] Implement account-deactivation session invalidation.

### P2.3 — MFA

- [x] Implement `user_mfa_methods`.
- [x] Implement encrypted TOTP secret storage. _(Fernet key in `MFA_SECRET_ENCRYPTION_KEY`. TOTP is implemented in `app/core/mfa.py`.)_
- [x] Implement `mfa_recovery_codes`.
- [x] Implement hashed, single-use recovery codes. _(10 codes per enrollment, SHA-256 hashes, single use.)_
- [x] Enforce MFA for SCHOOL_ADMIN. _(Login returns `mfa_enrollment_required` until TOTP is set up. Role list in `MFA_REQUIRED_ROLES`.)_
- [x] Support MFA enrollment for other staff. _(Signed-in staff can enable or replace TOTP. Replacing needs the current password.)_

### P2.4 — Audit

- [x] Implement `audit_logs`.
- [x] Record security events. _(Login, failed login, logout, refresh reuse, MFA verify, enable and disable, password reset.)_
- [x] Record sensitive administrative changes. _(User creation, deactivation, session revocation.)_
- [ ] Record important academic and financial changes. _(Waits for the academic and finance modules, P3 to P9.)_
- [x] Record export and document access events where required. _(Report export creation and download, and student and staff document downloads, are audited.)_
- [x] Prevent ordinary application updates or deletion of audit records. _(Database trigger: UPDATE and DELETE raise an error.)_
- [x] Implement authorized audit-log access. _(`GET /api/v1/audit-logs`, needs `audit.read`.)_

### PRs

```text
feat(users): add identity models, roles and permissions
feat(auth): add secure jwt sessions and refresh rotation
feat(auth): add mfa and password recovery
feat(audit): add append-only audit logging
```

### Exit criteria

- Login, refresh, logout and session revocation work.
- SCHOOL_ADMIN MFA is enforced.
- Unauthorized users cannot access protected resources.
- Audit events are recorded.
- Browser login flow is verified through a minimal React screen.

---

## PHASE P3 — School Settings and Academic Structure

**Branch:** `feature/academics`

### P3.1 — School settings

- [x] Create `school_settings`.
- [x] Enforce one logical school settings record. _(Unique `singleton` column, plus a check constraint.)_
- [x] Implement school profile management. _(`GET` and `PUT /api/v1/settings/school`.)_
- [ ] Link the school logo to `stored_files` when document storage is available. _(Waits for P4.4.)_
- [x] Create `system_settings`.
- [x] Implement authorized settings management. _(`/api/v1/settings/system`, needs `settings.manage`.)_
- [x] Keep secrets outside database settings. _(Only known setting keys are accepted, so a secret cannot be stored.)_

### P3.2 — Academic structure

- [x] Create `academic_years`.
- [x] Enforce at most one current academic year. _(Unique index on `is_current`.)_
- [x] Create `academic_terms`.
- [x] Enforce term/year relationships. _(FK to `academic_years`; unique `(academic_year_id, term_number)`.)_
- [x] Enforce valid and non-overlapping term dates.
- [x] Create `grade_levels`.
- [x] Create reusable `class_sections`.
- [x] Do not add academic-year ownership to class sections.
- [x] Do not add class-teacher or room fields to class sections.
- [x] Create `subjects`.
- [x] Create `rooms`.
- [x] Implement authorized CRUD operations. _(Needs `settings.manage`.)_

### P3.3 — Academic configuration tests

- [x] Test one-current-year rule. _(Create and promote-to-current, plus a database-level check.)_
- [x] Test term date validation. _(Inside the year, no overlap, adjacent terms, end after start, update re-checked.)_
- [x] Test duplicate grade and class codes. _(Case-insensitive.)_
- [x] Test reusable class sections across academic years.
- [x] Test settings permissions. _(Writes need `settings.manage`; reads stay open to staff.)_

### PRs

```text
feat(school): add school profile and system settings
feat(academics): add academic years and terms
feat(academics): add grades, reusable classes, subjects and rooms
```

### Exit criteria

SCHOOL_ADMIN can configure a complete academic year, its terms, grades, reusable class sections and subjects.

---

## PHASE P4 — Students, Guardians and Staff

**Branch:** `feature/people-management`

### P4.1 — Students

- [x] Create `students`.
- [x] Link students to `people`. _(Unique `person_id` FK.)_
- [x] Implement student CRUD. _(List, create, read, update, archive.)_
- [x] Implement admission-number generation. _(Atomic counter per year.)_
- [x] Support configurable admission-number format. _(Uses `admission_number_format`.)_
- [x] Support manual legacy admission numbers.
- [x] Enforce uniqueness and never recycle admission numbers.
- [x] Implement admission validation. _(Date of birth before admission, unique numbers.)_
- [x] Implement authorized student archival. _(Needs `students.archive`; keeps the record.)_

### P4.2 — Guardians

- [x] Create `guardians`.
- [x] Create `student_guardians`.
- [x] Enforce unique guardian/student relationship.
- [x] Enforce one primary guardian per student. _(Partial unique index, plus clearing the old primary.)_
- [x] Implement multiple guardians per student.
- [x] Implement one guardian linked to multiple students.
- [x] Implement guardian relationship management. _(Add, update and remove links.)_
- [x] Do not create guardian login accounts. _(Guardians have no user link.)_
- [x] Do not implement guardian portal access.

### P4.3 — Staff

- [x] Create `departments`.
- [x] Create `staff`.
- [x] Link staff to `people`. _(Unique `person_id` FK.)_
- [x] Enforce unique employee numbers. _(Case-insensitive.)_
- [x] Implement staff CRUD. _(List, create, read, update.)_
- [x] Implement employment status management. _(Update employment status.)_
- [x] Keep staff login accounts separate from staff records. _(Staff has no user link.)_
- [x] Restrict user-account creation to authorized administrators. _(Already via `users.manage`.)_

### P4.4 — Documents

- [x] Create `stored_files`.
- [x] Configure private object storage. _(S3-compatible via boto3; in-memory for dev and tests.)_
- [x] Implement upload authorization.
- [x] Implement file type and size validation.
- [x] Create `student_documents`.
- [x] Create `staff_documents`.
- [x] Implement authorized downloads.
- [x] Prevent deletion of referenced files. _(Only removes the object when no links remain.)_

### PRs

```text
feat(students): add student records and admission numbering
feat(guardians): add guardian profiles and student relationships
feat(staff): add staff and department management
feat(documents): add private student and staff document storage
```

### Exit criteria

An authorized administrator can create and manage a complete student record, guardian relationships, staff records and associated documents.

---

## PHASE P5 — Enrollment, Placement and Promotion

**Branch:** `feature/enrollment`

### Tasks

- [x] Create `enrollments`.
- [x] Enforce unique student/year enrollment. _(Unique constraint on student and year.)_
- [x] Create `class_placements`.
- [x] Support enrollment without a class placement. _(Placements are optional rows.)_
- [x] Support multiple historical placements. _(Closed placements are kept.)_
- [x] Enforce one active placement. _(Partial unique index on open placements.)_
- [x] Prevent overlapping placement periods. _(Service check inside the enrollment lock.)_
- [x] Validate placement dates against academic year.
- [x] Implement transactional class-capacity checks. _(Class row is locked during the count.)_
- [x] Implement student class roster endpoint.
- [x] Implement class transfer workflow. _(Closes the old placement and adds a new one.)_
- [x] Preserve historical placements.
- [x] Implement annual promotion workflow. _(Decisions are proposed, then approved or rejected.)_
- [x] Implement repeat, transfer, withdrawal and unassigned decisions.
- [x] Require administrator review for promotion decisions. _(A different administrator with `enrollments.promote` must review.)_
- [x] Implement class-teacher assignment management.

### PR

`feat(enrollment): add annual enrollment, class placements and transfer workflows`

### Exit criteria

- Students can be enrolled for an academic year.
- Students can remain unassigned.
- Transfers preserve history.
- Capacity cannot be exceeded through concurrent requests.
- Promotion creates the next academic year's enrollment.
- No automatic blanket promotion occurs.

---

## PHASE P6 — Timetable

**Branch:** `feature/timetable`

### Tasks

- [x] Create `class_subject_assignments`.
- [x] Create `timetable_slots`.
- [x] Link assignments to academic years, classes, subjects and staff.
- [x] Support effective dates.
- [x] Support optional room assignment.
- [x] Implement weekly timetable management. _(Monday is 1 and Sunday is 7.)_
- [x] Prevent teacher double-booking. _(Checked under a timetable write lock.)_
- [x] Prevent class timetable overlaps.
- [x] Prevent room double-booking.
- [x] Validate assignment date ranges. _(Dates stay inside the academic year and cover slots.)_
- [x] Implement timetable CRUD. _(Started slots are ended with an end date; future slots can be deleted.)_
- [x] Implement class timetable view.
- [x] Implement teacher timetable view.
- [x] Preserve timetable history. _(Ended slots stay; past slots cannot be changed or deleted.)_

### PR

`feat(timetable): add academic assignments and conflict-safe timetable management`

### Exit criteria

Administrators can manage timetables without teacher, class or room conflicts. Teachers can view their assigned timetable.

---

## PHASE P7 — Attendance

**Branch:** `feature/attendance`

### Tasks

- [x] Create `attendance_sessions`.
- [x] Create `attendance_records`.
- [x] Create `attendance_correction_requests`.
- [x] Enforce one full-day session per class/date. _(Unique class, date and type.)_
- [x] Enforce one attendance record per student/session.
- [x] Validate student placement on attendance date. _(Class placement must cover the date.)_
- [x] Implement bulk attendance entry. _(Saves multiple records in one request.)_
- [x] Implement OPEN, SUBMITTED and LOCKED workflow.
- [x] Allow authorized teachers to mark attendance. _(Class teacher or subject teacher of the class on the date.)_
- [x] Allow corrections while session is open. _(Direct record edits while OPEN.)_
- [x] Implement correction requests after submission.
- [x] Require authorized SCHOOL_ADMIN or HEAD_TEACHER review.
- [x] Prevent ordinary edits to locked sessions.
- [x] Preserve correction history. _(Old and proposed values stay on the request.)_
- [x] Implement attendance summaries and reports. _(Counts and rate per student from submitted and locked sessions.)_

### PR

`feat(attendance): add full-day attendance and authorized correction workflow`

### Exit criteria

Teachers can record attendance for assigned classes. Submitted corrections require authorization. Historical attendance remains accurate.

---

## PHASE P8 — Assessments, Grading and Results

**Branch:** `feature/assessments`

### P8.1 — Grading

- [x] Create `grading_scales`.
- [x] Create `grading_scale_levels`.
- [x] Implement versioned grading scales.
- [x] Validate grading ranges.
- [x] Prevent overlapping grade ranges.
- [x] Preserve grading versions used by published results.

### P8.2 — Assessments

- [x] Create `assessments`.
- [x] Create class/subject/term assessment workflow.
- [x] Separate operational and result workflow statuses.
- [x] Implement assessment creation and editing.
- [x] Validate maximum marks and assessment dates.
- [x] Enforce teacher class/subject assignment permissions.

### P8.3 — Results

- [x] Create `exam_results`.
- [x] Enforce unique assessment/student result.
- [x] Validate marks.
- [x] Calculate grades server-side.
- [x] Store grade and points snapshots.
- [x] Implement result entry.
- [x] Implement teacher submission.
- [x] Implement administrator/head-teacher review.
- [x] Implement return-for-correction workflow.
- [x] Implement approval and publication.
- [x] Create `result_correction_requests`.
- [x] Create immutable result revision history.
- [x] Prevent silent published-result changes.
- [x] Implement published-results reporting.

### PRs

```text
feat(assessments): add assessment and grading configuration
feat(results): add mark entry and result computation
feat(results): add submission, review and publication workflow
feat(results): add authorized published-result corrections
```

### Exit criteria

Teachers can enter and submit results. Authorized administrators can review and publish them. Published results remain historically consistent.

---

## PHASE P9 — Financial Management

**Branch:** `feature/finance`

This phase requires careful transaction and accounting tests.

### P9.1 — Fee configuration

- [x] Create `fee_categories`. _(Case-insensitive unique name; `/api/v1/fee-categories`.)_
- [x] Create `fee_structures`. _(One per academic year and grade level; `/api/v1/fee-structures`.)_
- [x] Create `fee_structure_items`.
- [x] Support annual and term-specific charges. _(No term means an annual charge.)_
- [x] Enforce term/year consistency. _(A term item must use a term in the structure academic year.)_
- [x] Implement authorized fee-structure management. _(Needs `finance.read` to view and `finance.fees.manage` to change.)_
- [x] Implement approved student discounts. _(Stored as approved by the acting user; `/api/v1/fee-discounts`.)_
- [x] Ensure discount values are validated. _(Percentage 1–100, fixed amount above zero, two decimal places.)_

### P9.2 — Invoices

- [x] Create `invoices`.
- [x] Create `invoice_items`.
- [x] Create `invoice_adjustments`.
- [x] Support annual and term-specific invoices.
- [x] Link invoices to student enrollment. _(The enrollment must match the student and year, and be ENROLLED.)_
- [x] Snapshot fee descriptions and amounts. _(Invoice lines do not change when fee structures or discounts change.)_
- [x] Implement invoice generation. _(`POST /api/v1/invoices`; needs `finance.invoice.create`.)_
- [x] Implement invoice issue and void workflows. _(Unpaid draft or issued invoices only.)_
- [x] Calculate invoice totals server-side. _(Charges plus adjustments; an adjustment cannot make the total negative.)_
- [x] Derive invoice balances from authoritative records. _(Response balance is derived; void invoices have zero balance.)_

### P9.3 — Payments

- [x] Create `payment_methods`. _(Code unique; `/api/v1/payment-methods`.)_
- [x] Create `payments`.
- [x] Create `payment_allocations`.
- [x] Create `payment_transactions`. _(Manual payments write one MANUAL row; idempotency key and provider reference are unique.)_
- [x] Implement manual payment recording. _(`POST /api/v1/payments`; needs `finance.payment.record`.)_
- [x] Implement unique payment references. _(Case-insensitive check.)_
- [x] Implement receipt numbering. _(Atomic counter; `RCP-<year>-<sequence>`.)_
- [x] Support partial payments.
- [x] Support one payment across multiple invoices.
- [x] Support multiple payments against one invoice.
- [x] Prevent over-allocation. _(Checked against the payment remaining amount and the invoice balance.)_
- [x] Enforce same-student payment/invoice relationships.

### P9.4 — Refunds and reversals

- [x] Create `refunds`.
- [x] Create `refund_allocations`.
- [x] Create `payment_adjustment_requests`.
- [x] Create `payment_reversals`.
- [x] Create `payment_reversal_allocations`.
- [x] Implement refund request and approval. _(A different user reviews each request.)_
- [x] Implement refund processing.
- [x] Implement reversal request and approval.
- [x] Implement reversal processing.
- [x] Prevent over-refunding. _(Pending and approved refunds hold the amount.)_
- [x] Prevent over-reversal.
- [x] Reconcile refund and reversal allocations against invoice balances.
- [x] Preserve original payment and allocation history.

### P9.5 — Financial reports and tests

- [x] Implement student balances. _(Endpoint: `/api/v1/reports/financial/student-balances`.)_
- [x] Implement invoice statements. _(Endpoint: `/api/v1/reports/financial/invoice-statements`.)_
- [x] Implement collection reports. _(Endpoint: `/api/v1/reports/financial/collections`.)_
- [x] Implement outstanding-balance reports. _(Endpoint: `/api/v1/reports/financial/outstanding-balances`.)_
- [x] Implement payment reconciliation. _(Endpoint: `/api/v1/reports/financial/payment-reconciliation`.)_
- [x] Test concurrent allocations.
- [x] Test duplicate payment references. _(Case-insensitive duplicate check.)_
- [x] Test refund and reversal limits.
- [x] Test invoice balance calculations.
- [x] Test transaction rollback.

### P9.6 — Future M-Pesa integration

- [ ] Implement Daraja integration when scheduled.
- [ ] Implement STK push.
- [ ] Implement callback validation.
- [ ] Implement provider transaction matching.
- [ ] Implement duplicate callback protection.
- [ ] Implement delayed transaction reconciliation.
- [ ] Implement provider failure handling.

M-Pesa integration is not required for the initial manual-payment workflow.

### PRs

```text
feat(finance): add fee structures and invoice generation
feat(finance): add manual payments and allocations
feat(finance): add refunds and payment reversals
feat(finance): add financial reports and reconciliation
```

### Exit criteria

Financial balances reconcile correctly. Refunds and reversals preserve complete history. Concurrent and duplicate operations cannot corrupt balances.

---

## PHASE P10 — Communications

**Branch:** `feature/communications`

### Tasks

- [x] Create `notification_templates`.
- [x] Create `notifications`.
- [x] Create `notification_preferences`.
- [x] Create `notification_outbox`.
- [x] Create `notification_delivery_attempts`.
- [x] Implement in-app staff notifications.
- [x] Implement notification read status.
- [x] Implement outbox event creation.
- [x] Implement worker processing.
- [x] Implement idempotency protection.
- [x] Implement retry and failure handling.
- [x] Create `announcements`.
- [x] Create `announcement_audiences`.
- [x] Implement staff announcement management.
- [x] Create `academic_events`.
- [x] Implement one-time academic calendar events.

SMS and email are deferred.

### PR

`feat(comms): add staff notifications, announcements and transactional outbox`

### Exit criteria

Business events reliably create in-app notifications. Retries do not create duplicate notifications.

---

## PHASE P11 — Reports, Exports and Dashboards

**Branch:** `feature/reports`

### Tasks

- [x] Implement student reports. _(Endpoint: `/api/v1/reports/students`.)_
- [x] Implement attendance reports. _(Endpoint: `/api/v1/reports/attendance`.)_
- [x] Implement academic reports. _(Endpoint: `/api/v1/reports/academic`. Published results only.)_
- [x] Implement published report cards. _(Endpoint: `/api/v1/reports/report-cards`. Published results only.)_
- [x] Implement financial reports. _(Existing `/api/v1/reports/financial/*` endpoints, plus financial report export.)_
- [x] Implement staff reports. _(Endpoint: `/api/v1/reports/staff`.)_
- [x] Implement dashboard summaries. _(Endpoint: `/api/v1/dashboard`, role-specific views.)_
- [x] Create `report_exports`.
- [x] Create optional `saved_report_filters`.
- [x] Link exports to `stored_files`.
- [x] Implement PDF generation using WeasyPrint.
- [x] Implement Excel exports.
- [x] Implement CSV exports.
- [x] Implement background generation for large reports. _(ARQ worker task `generate_report_export`.)_
- [x] Implement export authorization. _(Permission checks, report access checks and owner-only downloads.)_
- [x] Implement export expiry and retention. _(Expires after `REPORT_EXPORT_EXPIRY_HOURS`; worker removes files.)_
- [x] Implement dashboard caching where appropriate. _(Short in-process cache, `DASHBOARD_CACHE_TTL_SECONDS`.)_

### PR

`feat(reports): add authorized dashboards, reports and exports`

### Exit criteria

Authorized users can generate the reports permitted by their roles. Report cards use published results. Financial reports reconcile with financial records.

---

## PHASE P12 — Hardening, Backups and Production Deployment

**Branch:** `feature/production-hardening`

### Security

- [x] Review authentication and authorization. _(Argon2id, HttpOnly cookies, rotating refresh tokens, session revocation and permission checks reviewed and covered by tests.)_
- [x] Verify SCHOOL_ADMIN MFA enforcement.
- [x] Verify session revocation.
- [x] Verify CSRF and CORS controls. _(Added Origin/Referer allowlist validation and production-safe CORS validation.)_
- [x] Verify rate limiting. _(Email and IP login throttling with tests. General Redis request rate limiting is still open.)_
- [x] Validate uploads and downloads. _(Added content-signature checks for PDF/JPEG/PNG/DOCX; downloads stay authorized and audited.)_
- [x] Verify sensitive-data redaction. _(JSON log redaction added; production rejects `DEBUG=true`.)_
- [x] Run dependency security audits. _(CI runs `pip-audit` and `npm audit --omit=dev --audit-level=high`. Upgraded WeasyPrint to 70.0; both audits passed on 20 December 2026.)_
- [x] Review audit-log access. _(Needs `audit.read`; UPDATE and DELETE are blocked by trigger; covered by tests.)_

### Database and performance

- [x] Review indexes. _(Added `ix_login_attempts_ip_address_attempted_at`. Reviewed 39 foreign-key columns without leading indexes; most are actor reference columns not used as list filters.)_
- [x] Inspect important queries using `EXPLAIN ANALYZE`. _(Key queries checked on the development database; results and staging check note are in `docs/RUNBOOK.md`.)_
- [x] Review N+1 queries. _(Reviewed key list, report, dashboard, document, finance and enrollment paths; no blocking N+1 found.)_
- [x] Test transaction and locking behavior. _(Reviewed `FOR UPDATE` and advisory-lock paths; existing finance, assessment, enrollment and session tests exercise them.)_
- [x] Run realistic load tests. _(Local smoke load test with `backend/scripts/load_test.py`: 1000 requests, 50 concurrent, 0 errors. Production-sized staging load test is still required before capacity claims.)_
- [x] Validate connection pool settings. _(Added `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`, `DATABASE_POOL_TIMEOUT` and `DATABASE_POOL_RECYCLE_SECONDS`; tune on staging.)_
- [x] Review data retention and archival. _(Policies documented in `docs/RUNBOOK.md`; automatic purge for login attempts and cold archival for audit logs remain manual.)_

### Backups and recovery

- [x] Implement daily PostgreSQL backup. _(Production `backup` service runs `python -m app.cli backup-run` daily.)_
- [x] Store encrypted off-site copies. _(GPG encryption plus separate S3-compatible bucket. Encryption and restore tested locally; production bucket and key must be configured on the server.)_
- [x] Create `backup_records`.
- [x] Create `restore_test_records`.
- [x] Define retention policy. _(Default 30 days; configurable with `BACKUP_RETENTION_DAYS`.)_
- [x] Define RPO and RTO. _(RPO up to 24 hours with daily backups; RTO target 4 hours. Documented in `docs/RUNBOOK.md`.)_
- [x] Perform restore test. _(Local encrypted backup restored into a temporary database with checksum and table-count checks. Repeat on production after deployment.)_
- [x] Document recovery procedure. _(`docs/RUNBOOK.md` Section 4.)_

### Deployment

- [x] Configure production Docker Compose. _(`deploy/docker-compose.prod.yml`.)_
- [x] Configure Caddy and HTTPS. _(`deploy/Caddyfile`, `deploy/Dockerfile.caddy`; automatic HTTPS through Caddy.)_
- [x] Configure environment secrets. _(Template `.env.production.example`, gitignore rules, and startup validation. Real secrets must be set on the server.)_
- [x] Configure separate migration deployment job. _(One-shot `migrate` Compose service; not run in API workers.)_
- [x] Configure health checks. _(Compose checks for PostgreSQL, Redis, API, and migration completion; `/health` and `/api/v1/health` endpoints.)_
- [x] Configure monitoring and alerts. _(Health checks, JSON request logs with request IDs, and alert guidance in `docs/RUNBOOK.md`. Connect an external uptime/log alert provider on the server.)_
- [x] Configure centralized structured logging. _(API, worker and Caddy emit JSON logs; shipping to a central service is documented and must be enabled on the server.)_
- [x] Create `docs/RUNBOOK.md`.
- [ ] Verify production database backup. _(Run on the production server after first deployment.)_
- [ ] Verify production login and critical workflows. _(Run on the production server after first deployment.)_

### PR

`chore(infra): complete production hardening, backups and deployment`

### Exit criteria

Production deployment succeeds. Security checks pass. Backup restoration is demonstrated. Critical workflows pass end-to-end tests.

---

# 3. Frontend Implementation Plan

Frontend development is integrated with backend phases. Each workflow should be implemented after its API and business rules are ready.

## F0 — Frontend Foundation

**Branch:** `feature/frontend-foundation`

- [x] Initialize Vite, React and TypeScript.
- [x] Configure strict TypeScript.
- [x] Configure Tailwind and shadcn/ui.
- [x] Configure ESLint and Prettier.
- [x] Configure React Router.
- [x] Configure TanStack Query.
- [x] Configure generated OpenAPI types.
- [x] Configure openapi-fetch.
- [x] Configure cookie credentials.
- [x] Implement API error handling.
- [x] Implement application layout.
- [x] Implement sidebar, topbar and breadcrumbs.
- [x] Implement reusable form and table components.

## F1 — Authentication and Access

**Branch:** `feature/frontend-auth` _(merged in PR #27)_

- [x] Login screen.
- [x] Forgot-password screen.
- [x] Reset-password screen.
- [x] MFA verification.
- [x] Authentication context.
- [x] Protected routes.
- [x] Role-based navigation.
- [x] Session refresh.
- [x] Logout.
- [x] Session-expiry handling.

## F2 — School and Academic Management

**Branch:** `feature/frontend-academics` _(merged in PR #28)_

- [x] School profile settings.
- [x] System settings.
- [x] Academic-year management.
- [x] Term management.
- [x] Grade-level management.
- [x] Reusable class-section management.
- [x] Subject management.
- [x] Room management.

## F3 — People Management

**Branch:** `feature/frontend-people` _(merged in PR #29)_

- [x] Student list and filters.
- [x] Student detail page.
- [x] Student create/edit forms.
- [x] Admission-number workflow.
- [x] Guardian management.
- [x] Student-guardian relationship management.
- [x] Staff list and detail pages.
- [x] Department management.
- [x] Student and staff document uploads.

## F4 — Enrollment and Timetable

**Branch:** `feature/frontend-enrollment-timetable` _(merged in PR #30)_

- [x] Enrollment workflow.
- [x] Unassigned student list.
- [x] Class placement workflow.
- [x] Transfer workflow.
- [x] Promotion review.
- [x] Class roster.
- [x] Class-teacher assignment.
- [x] Class-subject-teacher assignment.
- [x] Timetable editor.
- [x] Timetable conflict feedback.
- [x] Class timetable view.
- [x] Teacher timetable view.

## F5 — Attendance

**Branch:** `feature/frontend-attendance` _(merged in PR #31)_

- [x] Teacher selects assigned class.
- [x] Bulk full-day attendance entry.
- [x] Attendance submission.
- [x] Attendance history.
- [x] Attendance summary.
- [x] Correction request form.
- [x] Authorized correction review.
- [x] Locked-session handling.

## F6 — Assessments and Results

**Branch:** `feature/frontend-assessments` _(merged in PR #32)_

- [x] Grading-scale management.
- [x] Assessment creation.
- [x] Assessment list and detail.
- [x] Marks entry grid.
- [x] Submission workflow.
- [x] Review and return workflow.
- [x] Approval and publication.
- [x] Result correction request.
- [x] Published result view.
- [x] Report-card preview.

## F7 — Finance

**Branch:** `feature/frontend-finance`

- [x] Fee category management.
- [x] Fee structure editor.
- [x] Fee discount workflow.
- [x] Invoice generation.
- [x] Invoice list and detail.
- [x] Invoice adjustment workflow.
- [x] Payment recording.
- [x] Payment allocation.
- [x] Receipt view and download.
- [x] Refund request and review.
- [x] Payment reversal workflow.
- [x] Payment reconciliation.
- [x] Financial reports.

## F8 — Communications

**Branch:** `feature/frontend-communications`

- [x] In-app notification list.
- [x] Notification read status.
- [x] Notification preferences.
- [x] Announcement creation and publishing.
- [x] Announcement audience selection.
- [x] Academic calendar management.
- [x] Notification delivery status for authorized administrators.

## F9 — Documents, Reports and Dashboards

**Branch:** `feature/frontend-reports`

- [x] Student documents.
- [x] Staff documents.
- [x] Report export requests.
- [x] Export status and downloads.
- [x] Student reports.
- [x] Attendance reports.
- [x] Academic reports.
- [x] Financial reports.
- [x] Admin dashboard.
- [x] Head-teacher dashboard.
- [x] Teacher dashboard.
- [x] Accountant dashboard.
- [x] Receptionist dashboard.

## F10 — Polish and Release

**Branch:** `feature/frontend-polish`

- [x] Empty states.
- [x] Loading states.
- [x] Error states.
- [x] Responsive mobile and tablet layouts.
- [x] Accessibility review.
- [x] Keyboard navigation.
- [x] Form validation review.
- [x] Permission-based navigation review.
- [x] Bundle-size review.
- [x] Lazy-loaded routes.
- [ ] End-to-end workflow verification.

---

# 4. Release Process

1. Complete phase checklists on `develop`.
2. Ensure CI is green.
3. Deploy to staging.
4. Run critical end-to-end workflows.
5. Verify migrations and database integrity.
6. Verify backups and restore readiness.
7. Open release PR from `develop` to `main`.
8. Review and merge the release PR.
9. Tag the release.
10. Deploy to production.
11. Update `CHANGELOG.md`.
12. Monitor the release.
13. Run a backup restore drill according to the recovery schedule.

---

# 5. Progress Tracker

Update this table as implementation progresses.

`☑` means complete and merged into `develop`. `◐` means in progress. `☐` means not started.

| Phase | Module | Branch | PR | Merged |
|---|---|---|---|---|
| P0 | Foundation | feature/infra-foundation | included in #2 | ☑ |
| P1 | Core database | feature/core-db-setup | #2 | ☑ |
| P2 | Identity and security | feature/auth-identity | #4, #5 | ◐ |
| P2.3 | MFA and password reset | feature/mfa-password-reset | #6 | ☑ |
| P2.4 | Audit log | feature/audit-log | #7 | ☑ |
| P3.1 | School settings | feature/school-settings | — | ☑ |
| P3.2 | Academic structure | feature/academic-structure | merged | ☑ |
| P3.3 | Academic configuration tests | feature/academic-config-tests | — | ◐ |
| P3 | School and academics | feature/academics | — | ☑ |
| P4.1 | Students | feature/students | merged | ☑ |
| P4.2 | Guardians | feature/guardians | merged | ☑ |
| P4.3 | Staff | feature/staff | merged | ☑ |
| P4.4 | Documents | feature/documents | #14 | ☑ |
| P4 | People management | | | ☑ |
| P5 | Enrollment | feature/enrollment | #15 | ☑ |
| P6 | Timetable | feature/timetable | #16 | ☑ |
| P7 | Attendance | feature/attendance | #17 | ☑ |
| P8 | Assessments and results | feature/assessments | #18 | ☑ |
| P9 | Finance | feature/finance-reports | #22 | ☑ |
| P10 | Communications | feature/communications | #23 | ☑ |
| P11 | Reports and exports | feature/reports | #24 | ☑ |
| P12 | Hardening and deployment | feature/production-hardening | — | ◐ |
| F0 | Frontend foundation | feature/frontend-foundation | #26 | ☑ |
| F1 | Authentication | feature/frontend-auth | #27 | ☑ |
| F2 | School and academics | feature/frontend-academics | #28 | ☑ |
| F3 | People management | feature/frontend-people | #29 | ☑ |
| F4 | Enrollment and timetable | feature/frontend-enrollment-timetable | #30 | ☑ |
| F5 | Attendance | feature/frontend-attendance | #31 | ☑ |
| F6 | Assessments and results | feature/frontend-assessments | #32 | ☑ |
| F7 | Finance | feature/frontend-finance | — | ☑ |
| F8 | Communications | feature/frontend-communications | — | ☑ |
| F9 | Reports and dashboards | feature/frontend-reports | #35 | ☑ |
| F10 | Polish and release | feature/frontend-polish | — | ◐ |

---

# 6. Implementation Rules

1. `architecture.md` is the source of truth for system architecture and approved domain relationships.
2. `BUILD_PLAN.md` is the source of truth for implementation order and progress.
3. The database schema is implemented using SQLAlchemy models and Alembic migrations.
4. SQL examples in documentation are explanatory; do not run illustrative snippets as production setup instructions.
5. Every business rule must be implemented and tested in the backend.
6. Database constraints must protect critical integrity rules.
7. Financial and academic history must not be silently overwritten.
8. No feature outside approved Version 1 scope should be introduced without an explicit design decision.
9. Complete one logical feature branch and PR at a time.
10. Update both documents whenever an approved architecture or implementation decision changes.

**Build Plan v2.0 — Approved Design.**