# School Management System — Architecture

> **Status:** Architecture v3.0 — Approved Design  
> **Owner:** Solo Developer  
> **Last updated:** 7 December 2026  
> **Architecture style:** Modular Monolith  
> **Initial deployment:** Single School  
> **Database:** PostgreSQL 16+  
> **Companion document:** `docs/BUILD_PLAN.md`

---

# 1. Purpose and Scope

A secure, web-based School Management System (SMS) designed to manage the academic, administrative, financial and operational activities of one educational institution.

The system will provide centralized management of students, guardians, staff, academic activities, attendance, assessments, results, fees, payments, communications and reporting.

## 1.1 Primary objectives

- Centralize school administration and academic operations.
- Maintain accurate student and academic records.
- Provide secure role-based access to school information.
- Support reliable financial transactions and payment reconciliation.
- Maintain historical academic and financial information.
- Automate notifications, reports and administrative processes.
- Provide a maintainable foundation for future expansion.

## 1.2 Scalability objective

The initial engineering target is 5,000–10,000 concurrent users, subject to realistic load testing and infrastructure capacity validation.

This is a target, not a guarantee of capacity on modest infrastructure.

## 1.3 Version 1 scope

| Module | Functionality |
|---|---|
| Identity and access | Staff accounts, authentication, roles, permissions and sessions |
| School administration | School profile and system settings |
| Academic structure | Academic years, terms, grades, classes, subjects and rooms |
| Student management | Admissions, profiles and student records |
| Guardian management | Guardian profiles and student relationships |
| Staff management | Staff profiles and employment records |
| Enrollment | Annual enrollment, placements, transfers and promotion |
| Timetable | Class schedules, teachers and rooms |
| Attendance | Full-day attendance and correction workflow |
| Assessments | Assessment creation, mark entry and review |
| Results | Grading, approval, publication and report cards |
| Finance | Fee structures, invoices, payments, allocations, refunds and reversals |
| Communications | In-system staff notifications and announcements |
| Calendar | One-time academic events |
| Documents | Student and staff document management |
| Reports | Academic, financial, attendance and administrative reports |
| Audit | Security, financial, academic and administrative audit history |
| Operations | Backups, monitoring and background processing |

## 1.4 Explicitly outside Version 1

- Multi-tenant SaaS functionality.
- Guardian and student login portals.
- Public staff registration.
- Automated SMS and email delivery.
- Lesson-level or multiple-session attendance.
- Recurring calendar events.
- Library, transport, hostel and payroll modules.
- Native Android and iOS applications.
- Offline synchronization.
- Biometric attendance.
- Advanced learning management functionality.

The database and module boundaries should not prevent future extensions, but future functionality must not be implemented prematurely.

---

# 2. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Frontend | React 18 + TypeScript + Vite | Web application |
| Styling | Tailwind CSS | Responsive styling |
| Components | shadcn/ui + Radix UI | Accessible UI |
| Routing | React Router | Application navigation |
| Server state | TanStack Query | API data and caching |
| Forms | React Hook Form + Zod | Form handling and validation |
| API client | openapi-typescript + openapi-fetch | Generated API integration |
| Backend | FastAPI + Python 3.12 | REST API |
| ORM | SQLAlchemy 2.0 Async | Database operations |
| Migrations | Alembic | Schema versioning |
| Validation | Pydantic v2 | Request and response validation |
| Database | PostgreSQL 16+ | Primary data store |
| Cache and rate limiting | Redis 7+ | Temporary data and rate limits |
| Background jobs | ARQ | Asynchronous processing |
| PDF generation | WeasyPrint | Reports and receipts |
| Authentication | JWT access tokens and rotating refresh tokens | Session management |
| Reverse proxy | Caddy | HTTPS and reverse proxy |
| Containers | Docker Compose | Development and deployment |
| CI/CD | GitHub Actions | Automated quality checks |
| Backend testing | Pytest | Unit and integration tests |
| Frontend testing | Vitest | Frontend tests |
| E2E testing | Playwright | Browser workflow testing |
| Load testing | Locust or k6 | Performance validation |
| File storage | S3-compatible object storage | Private documents and exports |
| Monitoring | Structured logs and error monitoring | Operational visibility |

## 2.1 Architectural decision

The system will use a modular monolith.

Microservices, Kubernetes, Kafka and distributed infrastructure will not be introduced without a demonstrated technical or operational requirement.

---

# 3. System Architecture

```text
                   SCHOOL USERS
                        |
                        v
                 HTTPS / CADDY
                        |
              +---------+---------+
              |                   |
              v                   v
        REACT FRONTEND       FASTAPI BACKEND
        Static SPA             /api/v1
                                    |
                   +----------------+----------------+
                   |                |                |
                   v                v                v
              API ROUTERS       SERVICES       AUTHORIZATION
                   |                |
                   +-------+--------+
                           |
                           v
                     SQLALCHEMY ORM
                           |
                +----------+----------+
                |                     |
                v                     v
            POSTGRESQL              REDIS
           Main Database        Cache / Queue
                                      |
                                      v
                                 ARQ WORKERS
                                      |
                         +------------+-----------+
                         |            |           |
                         v            v           v
                    FILE STORAGE  NOTIFICATIONS  REPORTS
```

## 3.1 Architectural rules

1. API routers handle HTTP requests and responses.
2. Services contain business logic and domain rules.
3. SQLAlchemy handles database operations.
4. Authorization is enforced by the backend.
5. Financial and academic operations use explicit transactions.
6. Background workers handle long-running and retryable operations.
7. Modules communicate through defined service interfaces.
8. Modules must not bypass another module's business rules by directly modifying its data.
9. PostgreSQL remains the source of truth.
10. Redis is not permanent business-data storage.
11. Important business events use the transactional outbox pattern.
12. Domain-specific archival and retention rules replace universal soft deletion.

---

# 4. Repository Structure

The project will use a monorepo.

```text
school-ms/
├── .github/
│   └── workflows/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   ├── permissions.py
│   │   │   ├── dependencies.py
│   │   │   ├── exceptions.py
│   │   │   └── logging.py
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   ├── session.py
│   │   │   └── seed.py
│   │   ├── modules/
│   │   │   ├── identity/
│   │   │   ├── school/
│   │   │   ├── academics/
│   │   │   ├── students/
│   │   │   ├── guardians/
│   │   │   ├── staff/
│   │   │   ├── enrollment/
│   │   │   ├── timetable/
│   │   │   ├── attendance/
│   │   │   ├── examinations/
│   │   │   ├── finance/
│   │   │   ├── communications/
│   │   │   ├── documents/
│   │   │   ├── reports/
│   │   │   └── audit/
│   │   ├── workers/
│   │   └── utils/
│   ├── alembic/
│   ├── tests/
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── routes/
│   │   └── stores/
│   └── package.json
├── docs/
│   ├── architecture/
│   │   ├── architecture.md
│   │   ├── database-design.md
│   │   ├── security.md
│   │   └── decisions/
│   ├── api/
│   ├── BUILD_PLAN.md
│   ├── deployment.md
│   └── RUNBOOK.md
├── docker/
├── docker-compose.yml
├── docker-compose.prod.yml
├── .env.example
├── .gitignore
└── README.md
```

Each backend module should contain its models, schemas, routers, services, permissions and tests where appropriate.

Avoid unnecessary abstractions and empty modules.

---

# 5. Database Architecture

PostgreSQL is the primary source of truth.

The database uses normalized relational design, explicit foreign keys, database-level constraints and transaction-safe business operations.

The approved database model is authoritative for implementation.

## 5.1 Identity and people

Human identity is separate from authentication accounts. A person can exist without being able to log in.

### `people`

- `id` UUID primary key
- `first_name`
- `middle_name` nullable
- `last_name`
- `date_of_birth` nullable
- `gender` nullable
- `phone` nullable
- `email` nullable
- `address` nullable
- `created_at`
- `updated_at`

### `users`

- `id` UUID primary key
- `person_id` nullable unique FK to `people`
- `email`
- `password_hash`
- `is_active`
- `email_verified_at` nullable
- `last_login_at` nullable
- `created_at`
- `updated_at`

Email uniqueness must be case-insensitive.

### `roles`

- `id`
- `name` unique
- `description`
- `created_at`

### `permissions`

- `id`
- `code` unique
- `description`

### `user_role_assignments`

- `user_id` FK to `users`
- `role_id` FK to `roles`
- Composite primary key `(user_id, role_id)`

### `role_permissions`

- `role_id` FK to `roles`
- `permission_id` FK to `permissions`
- Composite primary key `(role_id, permission_id)`

### `refresh_tokens`

- `id`
- `session_id` FK to `user_sessions`
- `token_hash` unique
- `expires_at`
- `revoked_at` nullable
- `replaced_by_id` nullable self-reference
- `created_at`

Refresh tokens are hashed. Session ownership is authoritative through `user_sessions`; duplicate user and token-family ownership fields should not be independently maintained.

## 5.2 Students

### `students`

- `id`
- `person_id` unique FK to `people`
- `admission_number` unique
- `admission_date`
- `status`
- `created_at`
- `updated_at`

Admission numbers:

- Are generated sequentially using a configurable format, initially such as `PP-2027-0001`.
- Support manual legacy admission numbers.
- Are unique and never recycled.
- Must be generated transaction-safely.
- Have configurable prefix and year format.

## 5.3 Guardians

### `guardians`

- `id`
- `person_id` unique FK to `people`
- `occupation` nullable
- `created_at`

### `student_guardians`

- `id`
- `student_id` FK
- `guardian_id` FK
- `relationship`
- `is_primary`
- `is_emergency_contact`
- `can_receive_notifications`
- `created_at`

Constraints:

- Unique `(student_id, guardian_id)`.
- At most one primary guardian per student through a partial unique index.
- A guardian may be associated with multiple students.

There are no guardian accounts or guardian portals in Version 1.

## 5.4 Staff

### `departments`

- `id`
- `name` unique
- `description` nullable
- `is_active`

### `staff`

- `id`
- `person_id` unique FK to `people`
- `employee_number` unique
- `department_id` nullable FK to `departments`
- `job_title`
- `employment_type`
- `employment_status`
- `hire_date`
- `created_at`
- `updated_at`

Staff records and user accounts are separate. A staff member only receives a login account when authorized.

## 5.5 Academic structure

### `academic_years`

- `id`
- `name` unique
- `start_date`
- `end_date`
- `status`
- `is_current`
- `created_at`
- `updated_at`

At most one academic year can be current.

### `academic_terms`

- `id`
- `academic_year_id` FK
- `term_number`
- `name`
- `start_date`
- `end_date`
- `status`

Unique `(academic_year_id, term_number)`.

Terms must fall within their academic year and must not overlap.

### `grade_levels`

- `id`
- `name` unique
- `code` unique
- `sequence`
- `is_active`

### `class_sections`

- `id`
- `grade_level_id` FK
- `code` unique
- `name`
- `capacity`
- `is_active`
- `created_at`
- `updated_at`

Class sections are reusable grade/stream definitions. They do not contain `academic_year_id`, `class_teacher_id` or `room_name`.

Capacity is the default section capacity. Any future year-specific capacity requirement must be modeled separately.

### `subjects`

- `id`
- `code` unique
- `name`
- `description` nullable
- `is_active`

### `rooms`

- `id`
- `name` unique
- `capacity`
- `status`

## 5.6 Enrollment and class placement

### `enrollments`

- `id`
- `student_id` FK
- `academic_year_id` FK
- `enrollment_date`
- `status`: ENROLLED, COMPLETED, WITHDRAWN, TRANSFERRED
- `notes` nullable
- `created_at`
- `updated_at`

Unique `(student_id, academic_year_id)`.

### `class_placements`

- `id`
- `enrollment_id` FK
- `class_section_id` FK
- `start_date`
- `end_date` nullable
- `reason`: INITIAL_PLACEMENT, PROMOTION, TRANSFER, ADMINISTRATIVE_CHANGE
- `notes` nullable
- `created_at`
- `updated_at`

Rules:

- An enrollment may have zero placements.
- An enrollment may have multiple historical placements.
- Only one active placement may exist at a time.
- Placement dates must be within the enrollment's academic year.
- Placement periods must not overlap.
- Transfers close the old placement and create a new placement.
- Capacity checks must be transaction-safe.
- Unassigned students remain valid enrollment records.

Promotion, repetition, transfer, withdrawal and unassigned decisions are administrator-managed. There is no blanket automatic promotion.

### `class_teacher_assignments`

- `id`
- `academic_year_id` FK
- `class_section_id` FK
- `staff_id` FK
- `effective_from`
- `effective_to` nullable
- `created_at`
- `updated_at`

Class-teacher assignment is year-specific and separate from the reusable class section.

## 5.7 Subject and timetable assignments

### `class_subject_assignments`

- `id`
- `academic_year_id` FK
- `class_section_id` FK
- `subject_id` FK
- `staff_id` FK
- `effective_from`
- `effective_to` nullable
- `created_at`
- `updated_at`

### `timetable_slots`

- `id`
- `class_subject_assignment_id` FK
- `room_id` nullable FK
- `day_of_week`
- `start_time`
- `end_time`
- `effective_from`
- `effective_to` nullable
- `created_at`
- `updated_at`

Rules:

- End time must be after start time.
- Teachers cannot have simultaneous assignments.
- Classes cannot have overlapping lessons.
- Rooms cannot be double-booked.
- Assignments must be valid for the applicable academic year and dates.
- Historical timetable records must remain available.

The initial timetable is weekly recurring. Effective dates control its applicability; recurrence rules beyond this are deferred.

## 5.8 Attendance

Version 1 supports one full-day attendance session per class per date.

### `attendance_sessions`

- `id`
- `academic_year_id` FK
- `academic_term_id` FK
- `class_section_id` FK
- `attendance_date`
- `session_type`: FULL_DAY
- `taken_by` FK to `users`
- `status`: OPEN, SUBMITTED, LOCKED
- `notes` nullable
- `submitted_at` nullable
- `locked_at` nullable
- `created_at`
- `updated_at`

Unique `(class_section_id, attendance_date, session_type)`.

### `attendance_records`

- `id`
- `attendance_session_id` FK
- `student_id` FK
- `status`: PRESENT, ABSENT, LATE, EXCUSED, HALF_DAY
- `arrival_time` nullable
- `remarks` nullable
- `recorded_by` FK to `users`
- `created_at`
- `updated_at`

Unique `(attendance_session_id, student_id)`.

A student must have a valid placement in the session's class on the attendance date.

### `attendance_correction_requests`

- `id`
- `attendance_record_id` FK
- `requested_by` FK
- `old_status`
- `proposed_status`
- `reason`
- `reviewed_by` nullable FK
- `review_status`
- `review_comment` nullable
- `reviewed_at` nullable
- `created_at`

Corrections preserve original values and are auditable. If corrections include arrival time or remarks, those before/after values must also be preserved.

Teachers may correct attendance while the session is open. Post-submission changes require authorized SCHOOL_ADMIN or HEAD_TEACHER review. Locked sessions cannot be edited through ordinary operations.

## 5.9 Assessments, grading and results

An assessment represents one class, one subject, one term and one assessment event.

### `grading_scales`

- `id`
- `name`
- `version`
- `status`
- `created_at`

### `grading_scale_levels`

- `id`
- `grading_scale_id` FK
- `minimum_percentage`
- `maximum_percentage`
- `grade`
- `points`
- `description` nullable

Grading ranges must not overlap. A grading-scale version used by published results must remain historically stable.

### `assessments`

- `id`
- `academic_term_id` FK
- `class_section_id` FK
- `subject_id` FK
- `grading_scale_id` FK
- `title`
- `assessment_type`: CAT, MIDTERM, ENDTERM, ASSIGNMENT, PRACTICAL
- `assessment_date`
- `maximum_marks`
- `weight_percentage` nullable
- `operational_status`
- `workflow_status`: NOT_SUBMITTED, SUBMITTED, RETURNED, APPROVED, PUBLISHED
- `created_by` FK
- `submitted_by` nullable FK
- `submitted_at` nullable
- `reviewed_by` nullable FK
- `reviewed_at` nullable
- `review_comment` nullable
- `returned_at` nullable
- `published_by` nullable FK
- `published_at` nullable
- `created_at`
- `updated_at`

Operational status and result workflow status are separate concepts.

### `exam_results`

- `id`
- `assessment_id` FK
- `student_id` FK
- `marks_obtained`
- `grade_snapshot` nullable
- `points_snapshot` nullable
- `remarks` nullable
- `entered_by` FK
- `created_at`
- `updated_at`

Unique `(assessment_id, student_id)`.

Marks cannot be negative or exceed maximum marks. The student must have belonged to the class on the assessment date.

### `result_correction_requests`

- `id`
- `exam_result_id` FK
- `requested_by` FK
- `original_marks`
- `proposed_marks`
- `reason`
- `status`: PENDING, APPROVED, REJECTED
- `reviewed_by` nullable FK
- `review_comment` nullable
- `reviewed_at` nullable
- `created_at`

### Result revision history

A separate immutable result revision table preserves previous and new marks, grades and points, the actor, reason and timestamp.

Teachers enter and submit results. SCHOOL_ADMIN or authorized HEAD_TEACHER reviews, returns or approves them. Publication is restricted to authorized administrators.

Published results cannot be silently changed. Corrections require the approved correction workflow.

Report cards use published results only.

## 5.10 Financial management

All monetary values use `NUMERIC(12,2)`. Application calculations use decimal arithmetic, never binary floating point.

KES is the initial configured currency.

### `fee_categories`

- `id`
- `name` unique
- `description` nullable
- `is_active`

### `fee_structures`

- `id`
- `academic_year_id` FK
- `grade_level_id` FK
- `name`
- `description` nullable
- `is_active`
- `created_by` FK
- `created_at`
- `updated_at`

### `fee_structure_items`

- `id`
- `fee_structure_id` FK
- `fee_category_id` FK
- `academic_term_id` nullable FK
- `description`
- `amount`

A term-specific item must belong to the same academic year as its fee structure.

### `invoices`

- `id`
- `student_id` FK
- `enrollment_id` FK
- `academic_year_id` FK
- `academic_term_id` nullable FK
- `invoice_number` unique
- `issue_date`
- `due_date`
- `total_amount`
- `status`: DRAFT, ISSUED, PARTIALLY_PAID, PAID, OVERDUE, VOID
- `issued_by` nullable FK
- `issued_at` nullable
- `created_at`
- `updated_at`

An annual invoice may have no academic term. A term-specific invoice must reference a term belonging to the invoice's academic year.

The invoice, enrollment and student references must agree.

### `invoice_items`

- `id`
- `invoice_id` FK
- `fee_category_id` nullable FK
- `description`
- `quantity`
- `unit_amount`
- `total_amount`

Issued invoice lines are snapshots and must not change when a fee structure is edited.

### `invoice_adjustments`

- `id`
- `invoice_id` FK
- `type`: DISCOUNT, CREDIT, ADDITIONAL_CHARGE
- `amount`
- `reason`
- `requested_by` FK
- `approved_by` nullable FK
- `approved_at` nullable
- `created_at`

### `payment_methods`

- `id`
- `name`
- `code` unique
- `is_active`

### `payments`

- `id`
- `student_id` FK
- `payment_reference` unique
- `amount`
- `payment_method_id` FK
- `transaction_reference` nullable
- `payment_date`
- `recorded_by` FK
- `status`: PENDING, COMPLETED, PARTIALLY_REVERSED, REVERSED, FAILED
- `receipt_number` nullable unique
- `receipt_issued_at` nullable
- `created_at`
- `updated_at`

### `payment_allocations`

- `id`
- `payment_id` FK
- `invoice_id` FK
- `amount_allocated`
- `created_at`

A payment may be allocated across invoices, and an invoice may receive multiple payments. A payment and invoice must belong to the same student.

### `payment_transactions`

- `id`
- `payment_id` nullable FK
- `provider`
- `provider_reference`
- `external_transaction_id` nullable
- `idempotency_key`
- `transaction_status`
- `response_metadata` JSONB
- `created_at`
- `updated_at`

Provider event identifiers and idempotency keys must be protected against duplicate processing.

### `refunds`

- `id`
- `payment_id` FK
- `amount`
- `reason`
- `refund_reference` unique
- `status`: PENDING, APPROVED, COMPLETED, FAILED, REJECTED
- `requested_by` FK
- `approved_by` nullable FK
- `processed_by` nullable FK
- `processed_at` nullable
- `created_at`

### `refund_allocations`

- `id`
- `refund_id` FK
- `payment_allocation_id` FK
- `amount`
- `created_at`

This records the portion of a refund attributable to an existing invoice allocation. A refund of unallocated funds does not require an allocation row.

### `payment_adjustment_requests`

- `id`
- `payment_id` FK
- `request_type`: REVERSAL, CORRECTION
- `reason`
- `requested_by` FK
- `status`: PENDING, APPROVED, REJECTED
- `reviewed_by` nullable FK
- `review_comment` nullable
- `reviewed_at` nullable
- `created_at`

### `payment_reversals`

- `id`
- `payment_id` FK
- `payment_adjustment_request_id` FK
- `amount`
- `reason`
- `processed_by` FK
- `processed_at`
- `created_at`

### `payment_reversal_allocations`

- `id`
- `payment_reversal_id` FK
- `payment_allocation_id` FK
- `amount`
- `created_at`

### `fee_discounts`

- `id`
- `student_id` FK
- `discount_type`: PERCENTAGE, FIXED_AMOUNT
- `discount_value`
- `reason`
- `academic_year_id` nullable FK
- `academic_term_id` nullable FK
- `approved_by` FK
- `approved_at`
- `is_active`
- `created_at`

Discounts are applied through invoice adjustments. The applied monetary amount is recorded; historical invoices do not recalculate when discount settings change.

### Financial integrity rules

1. Payments are not deleted or silently overwritten.
2. Corrections and reversals are separate financial records.
3. Refunds cannot exceed the remaining refundable amount.
4. Reversals cannot exceed the remaining reversible amount.
5. Refund and reversal allocations reduce the net valid amount credited to invoices.
6. Allocations cannot exceed the payment's remaining available amount.
7. Allocations cannot exceed the eligible invoice balance.
8. Payments and invoices must belong to the same student.
9. Voided invoices cannot receive new allocations.
10. Financial balances are derived from valid charges, approved adjustments and net valid allocations.
11. Payment callbacks must be idempotent and reconcilable.
12. Financial operations use transactions and appropriate row locking.
13. Invoice and receipt references are unique; sequence gaps are acceptable.
14. Refunds and reversals require authorized workflows.

M-Pesa integration is deferred from initial manual payment operation, but the schema supports provider transactions and future reconciliation.

## 5.11 Notifications and announcements

### `notification_templates`

- `id`
- `name`
- `channel`: IN_APP, SMS, EMAIL
- `subject` nullable
- `body`
- `is_active`
- `created_at`
- `updated_at`

### `notifications`

- `id`
- `recipient_user_id` FK
- `template_id` nullable FK
- `outbox_event_id` nullable FK
- `title`
- `message`
- `channel`
- `delivery_status`
- `related_entity_type` nullable
- `related_entity_id` nullable
- `sent_at` nullable
- `read_at` nullable
- `created_at`

Delivery status and read status are separate. `read_at` applies to in-app notifications. One outbox event can create at most one notification per recipient and channel.

### `notification_preferences`

- `id`
- `user_id` FK
- `channel`
- `is_enabled`
- `created_at`
- `updated_at`

Unique `(user_id, channel)`.

### `notification_outbox`

- `id`
- `event_type`
- `event_id`
- `idempotency_key` unique
- `payload` JSONB
- `status`: PENDING, PROCESSING, COMPLETED, FAILED
- `attempts`
- `available_at`
- `processed_at` nullable
- `last_error` nullable
- `created_at`

### `notification_delivery_attempts`

- `id`
- `notification_id` FK
- `provider_reference` nullable
- `status`
- `attempt_number`
- `error_message` nullable
- `attempted_at`

Attempt numbers must be unique within a notification.

Version 1 sends in-system notifications to staff. SMS and email are deferred.

The outbox event is committed in the same database transaction as the business operation that generates it. ARQ workers process events with retry and idempotency protection. A failed try increments `attempts`, sets `last_error` and schedules `available_at` with exponential backoff. After the maximum attempts the event becomes `FAILED`.

### `announcements`

- `id`
- `title`
- `message`
- `status`: DRAFT, PUBLISHED, ARCHIVED
- `publish_at` nullable
- `expires_at` nullable
- `created_by` FK
- `published_by` nullable FK
- `published_at` nullable
- `created_at`
- `updated_at`

### `announcement_audiences`

- `id`
- `announcement_id` FK
- `audience_type`
- `created_at`

Unique `(announcement_id, audience_type)`.

Initial audiences are staff groups only: `ALL_STAFF`, `TEACHING_STAFF`, `ADMINISTRATIVE_STAFF` and `FINANCE_STAFF`.

## 5.12 Academic calendar

### `academic_events`

- `id`
- `academic_term_id` nullable FK
- `title`
- `description` nullable
- `event_type`
- `start_at`
- `end_at`
- `is_all_day`
- `location` nullable
- `audience`
- `status`: DRAFT, PUBLISHED, CANCELLED
- `created_by` FK
- `created_at`
- `updated_at`

Events are one-time events in Version 1. End time must not precede start time. Recurrence is deferred. Event types are `TERM_START`, `TERM_END`, `EXAM`, `MEETING`, `HOLIDAY`, `ACTIVITY` and `OTHER`. The audience uses the same staff groups as announcements.

## 5.13 Documents and stored files

### `stored_files`

- `id`
- `original_filename`
- `storage_key` unique
- `mime_type`
- `file_size`
- `checksum` nullable
- `uploaded_by` FK
- `created_at`

Files are stored in private external object storage. PostgreSQL stores metadata only.

### `student_documents`

- `id`
- `student_id` FK
- `stored_file_id` FK
- `document_type`
- `description` nullable
- `uploaded_by` FK
- `created_at`

### `staff_documents`

- `id`
- `staff_id` FK
- `stored_file_id` FK
- `document_type`
- `description` nullable
- `uploaded_by` FK
- `created_at`

File downloads require backend authorization. Validate file type and size, use safe storage keys, and prevent deletion while referenced.

## 5.14 Reports and exports

### `report_exports`

- `id`
- `report_type`
- `file_format`: PDF, XLSX, CSV
- `generated_by` FK
- `status`: PENDING, PROCESSING, COMPLETED, FAILED, EXPIRED
- `stored_file_id` nullable FK
- `filter_config` JSONB
- `error_message` nullable
- `requested_at`
- `completed_at` nullable
- `expires_at` nullable
- `created_at`

### `saved_report_filters`

- `id`
- `user_id` FK
- `name`
- `report_type`
- `filter_config` JSONB
- `created_at`
- `updated_at`

Saved filters are optional for the first release.

Reports cover students, attendance, academics, finance, staff and dashboards.

Report permissions are enforced server-side. Teachers only see assigned classes and subjects. Accountants access permitted financial reports. SCHOOL_ADMIN has authorized school-wide access. HEAD_TEACHER has authorized academic and attendance access. Receptionists have only their permitted admission and registration reports.

Financial reports derive from authoritative financial records. Report cards use published results only.

Report endpoints are under `/api/v1/reports`. Teachers only see attendance reports for their assigned classes. Student, academic, staff and financial reports have separate permission checks. Report exports are requested through `POST /api/v1/report-exports`, require `reports.export` and the permission for the chosen report type, and can be downloaded only by their owner. Small exports are generated synchronously. Large exports are left `PENDING` and an ARQ worker generates the file and links it to `stored_files`. Export files expire after `REPORT_EXPORT_EXPIRY_HOURS`; a worker marks them `EXPIRED` and removes the stored file.

Dashboard totals are calculated initially. Aggregate tables and materialized views are deferred until performance measurements justify them. Dashboard summaries are cached briefly with `DASHBOARD_CACHE_TTL_SECONDS`. Each staff role gets its own dashboard view at `GET /api/v1/dashboard`.

Supported report types for exports are `STUDENT_SUMMARY`, `ATTENDANCE_SUMMARY`, `ACADEMIC_SUMMARY`, `REPORT_CARD`, `FINANCIAL_SUMMARY` and `STAFF_SUMMARY`. Formats are `PDF` (WeasyPrint), `XLSX` (openpyxl) and `CSV`.

## 5.15 Audit and security records

### `audit_logs`

- `id`
- `actor_user_id` nullable FK
- `action`
- `entity_type`
- `entity_id` nullable
- `before_data` JSONB nullable
- `after_data` JSONB nullable
- `ip_address` nullable
- `user_agent` nullable
- `created_at`

Audit logs are append-only through normal application operations. Never log passwords, token values, secrets or unnecessary personal information.

Implementation notes:

- `actor_type` is `USER` or `SYSTEM`, and `actor_source` says where the action came from (for example `api`).
- A database trigger on `audit_logs` rejects every `UPDATE` and `DELETE`, so even a bug in the application cannot rewrite history.
- An event is written in the same transaction as the change it describes. Failure events, such as a wrong password, commit on their own so they are not lost.
- Action names are stable strings, for example `auth.login_succeeded`, `auth.login_failed`, `auth.logout`, `auth.refresh_reuse_detected`, `auth.mfa_enabled`, `auth.mfa_disabled`, `auth.password_reset_completed`, `user.created`, `user.deactivated` and `user.sessions_revoked`.
- `GET /api/v1/audit-logs` reads the log. It needs the `audit.read` permission, and supports filters on action, entity and time range.

### `user_sessions`

- `id`
- `user_id` FK
- `token_family_id` unique
- `ip_address` nullable
- `user_agent` nullable
- `last_activity_at`
- `expires_at`
- `revoked_at` nullable
- `revocation_reason` nullable
- `created_at`

### `user_mfa_methods`

- `id`
- `user_id` FK
- `method_type`
- `secret_encrypted`
- `is_enabled`
- `verified_at` nullable
- `created_at`
- `updated_at`

### `mfa_recovery_codes`

- `id`
- `user_id` FK
- `code_hash`
- `used_at` nullable
- `created_at`

Recovery codes are hashed and single-use.

### `password_reset_tokens`

- `id`
- `user_id` FK
- `token_hash` unique
- `expires_at`
- `used_at` nullable
- `created_at`

### `login_attempts`

- `id`
- `email`
- `ip_address`
- `successful`
- `attempted_at`

Apply a retention policy to login attempt history.

## 5.16 School and system settings

### `school_settings`

A single logical school configuration record:

- `id`
- `school_name`
- `school_code`
- `logo_file_id` nullable FK to `stored_files`
- `address` nullable
- `phone` nullable
- `email` nullable
- `currency_code`
- `timezone`
- `created_at`
- `updated_at`

Enforce a single logical school settings record.

### `system_settings`

- `id`
- `setting_key` unique
- `setting_value` JSONB
- `description` nullable
- `updated_by` nullable FK
- `created_at`
- `updated_at`

School identity, currency and timezone belong in `school_settings`. Operational configuration such as session timeout, admission-number format and retention settings belongs in `system_settings`.

Do not store application secrets in either table. Academic periods and academic structure remain relational records, not generic JSON configuration.

Implementation notes:

- `school_settings` has a `singleton` boolean that is always true, with a unique constraint. The database rejects a second row.
- The profile API checks the currency code (three letters) and the timezone (`zoneinfo`), and normalizes the email address.
- `system_settings` accepts only keys from a fixed list in `app/services/settings_service.py`. Each key has a default and a type. An unknown key is a `400`, so a secret cannot be stored by accident.
- A `DELETE` on a system setting removes the stored value, and the default applies again.
- Profile and setting changes write an audit event with the old and new values.

## 5.17 Backups and operational tracking

### `backup_records`

- `id`
- `backup_type`: FULL, INCREMENTAL
- `storage_location`
- `status`: PENDING, RUNNING, COMPLETED, FAILED
- `file_size` nullable
- `checksum` nullable
- `started_at` nullable
- `completed_at` nullable
- `verified_at` nullable
- `created_at`

### `restore_test_records`

- `id`
- `backup_record_id` FK
- `tested_by` FK
- `status`: PENDING, PASSED, FAILED
- `tested_at` nullable
- `notes` nullable
- `created_at`

### `background_job_failures` (optional operational table)

- `id`
- `job_type`
- `job_reference` nullable
- `error_summary`
- `attempt_count`
- `status`: FAILED, RETRYING, RESOLVED
- `first_failed_at`
- `last_failed_at`
- `resolved_at` nullable
- `created_at`

ARQ remains the actual job queue. Monitoring and application logs remain external operational services.

Implementation notes:

- `backup_records` stores the artifact location, checksum, size and timestamps. It has no user foreign key because backups run as a system job. `restore_test_records` links to the backup record and to the user who ran the drill.
- `python -m app.cli backup-run` runs a full custom-format `pg_dump` with separate backup database credentials, encrypts the dump with GPG, uploads it to a separate S3-compatible bucket, checks the upload size, and writes audit events. Files older than `BACKUP_RETENTION_DAYS` are pruned after a successful run.
- `python -m app.cli restore-test` downloads the artifact, checks its SHA-256 checksum, decrypts it, restores it into a temporary database whose name ends with `_restore_test`, verifies the restored tables, drops the temporary database, and records the result.
- The production Compose `backup` service runs `backup-run` daily. Recovery Point Objective (RPO), Recovery Time Objective (RTO), retention and the recovery procedure are documented in `docs/RUNBOOK.md`.

---

# 6. Database-wide Engineering Rules

| Concern | Standard |
|---|---|
| Primary keys | UUID |
| Timestamps | TIMESTAMPTZ, stored in UTC |
| Currency | NUMERIC(12,2) |
| Currency code | ISO 4217, KES initial default |
| Foreign keys | Explicit constraints |
| Unique constraints | Enforced by PostgreSQL |
| Indexes | Based on query patterns |
| Migrations | Alembic |
| Transactions | Explicit service-level boundaries |
| Concurrency | Constraints, locks and transactions |
| Deletion | Domain-specific archival and retention |
| Financial history | Immutable events and reversing entries |
| Academic history | Preserved |
| Audit | Append-only through application operations |
| File storage | Private external object storage |

## 6.1 Critical constraints and indexes

The final implementation must include, where applicable:

- Case-insensitive unique user email.
- Unique role names and permission codes.
- Unique user-role and role-permission pairs.
- Unique student admission numbers and person relationships.
- Unique guardian-person and staff-person relationships.
- Unique student-guardian pairs.
- Partial unique index for one primary guardian per student.
- Partial unique index for one current academic year.
- Unique term number within an academic year.
- Unique enrollment per student and academic year.
- Non-overlapping class placement periods.
- Unique full-day attendance session per class/date.
- Unique attendance record per session/student.
- Timetable conflict prevention.
- Unique assessment result per assessment/student.
- Non-overlapping grading ranges.
- Unique invoice and payment references.
- Allocation, refund and reversal limits.
- Unique provider event identifiers and idempotency keys.
- Unique notification preference per user/channel.
- Unique outbox idempotency key.
- Unique file storage key.
- Audit entity lookup indexes.

Complex rules involving multiple tables must be enforced in service transactions and, where possible, reinforced with PostgreSQL constraints, exclusion constraints or triggers.

Do not rely on frontend validation for database integrity.

---

# 7. Authentication and Authorization

## 7.1 Initial roles

Only these roles are seeded for Version 1:

| Role | Responsibilities |
|---|---|
| SCHOOL_ADMIN | Overall school administration |
| HEAD_TEACHER | Academic oversight |
| TEACHER | Assigned classes, attendance and academic duties |
| ACCOUNTANT | Financial operations |
| RECEPTIONIST | Admissions and permitted student/guardian records |

No initial SUPER_ADMIN, REGISTRAR, PARENT or STUDENT application roles.

Registrar responsibilities are covered by permitted receptionist and school-administrator permissions.

Students and guardians are domain records, not login accounts in Version 1.

## 7.2 Authentication

JWT authentication uses secure HTTP-only cookies.

| Setting | Initial configuration |
|---|---|
| Access token | 15 minutes |
| Refresh token | 7 days initially |
| HttpOnly | True |
| Secure | True in production |
| SameSite | Lax |
| Refresh rotation | Enabled |
| Refresh token storage | Hashed in PostgreSQL |

Refresh token rotation revokes the previous token. Reuse detection revokes the affected token family/session.

Logout, password reset, account deactivation and administrator revocation must support server-side session invalidation.

### Login with MFA

1. The client sends the email and the password.
2. The server checks the password and the login throttle.
3. Without MFA the server opens the session and sets the cookies.
4. With MFA enabled the server opens no session. It returns a short-lived challenge token (5 minutes) and the status `mfa_required`.
5. The client sends the challenge token and one TOTP code, or one recovery code, to `/api/v1/auth/mfa/verify`. Only then are the cookies set.

A SCHOOL_ADMIN without MFA gets `mfa_enrollment_required` with an enrollment challenge. The client calls `/api/v1/auth/mfa/totp/start`, then `/api/v1/auth/mfa/totp/confirm` with one valid code. The confirm call returns the recovery codes once and sets the cookies.

TOTP secrets are stored encrypted with `MFA_SECRET_ENCRYPTION_KEY`. Recovery codes are stored as SHA-256 hashes and work once.

### Password reset

The request endpoint answers `202` for every email, so it does not reveal which accounts exist. A real account gets a random token, stored as a SHA-256 hash with a 30 minute expiry. A new request cancels the older unused tokens. The confirm endpoint needs the new password, ends every session of the user and marks the token used.

## 7.3 Security controls

- Argon2id password hashing only.
- CSRF protection for cookie-authenticated mutations.
- Origin and Referer validation.
- Strict CORS allowlist.
- Login rate limiting by email and by source IP.
- Temporary lockout or throttling after repeated failures.
- Secure password reset with expiring, single-use tokens.
- Configurable inactivity expiry.
- Session revocation by SCHOOL_ADMIN.
- Mandatory MFA for SCHOOL_ADMIN.
- MFA support for other staff.
- Encrypted MFA secrets.
- Hashed single-use recovery codes.
- Authentication event auditing.
- Secure HTTP-only cookies.
- Security response headers and request IDs on every API response.
- Upload content-signature checks in addition to MIME type and size limits.
- Production configuration validation rejects DEBUG, insecure cookies, non-HTTPS CORS origins, missing S3 storage, and missing backup encryption or off-site settings.
- No public staff registration.
- One-time secure bootstrap for the initial SCHOOL_ADMIN account.

## 7.4 Authorization

Use RBAC and resource-level authorization.

Example permissions:

```text
students.read
students.create
students.update
students.archive

attendance.read
attendance.mark
attendance.submit
attendance.correct.request
attendance.correct.approve

assessments.create
results.enter
results.submit
results.review
results.publish
results.correct.request
results.correct.approve

finance.read
finance.fees.manage
finance.invoice.create
finance.payment.record
finance.payment.allocate
finance.refund.request
finance.refund.approve
finance.reversal.approve

reports.academic.read
reports.financial.read
reports.export

staff.manage
users.manage
settings.manage
audit.read
```

A user's permissions must also consider their relationship with the requested resource.

Examples:

- Teachers can only access assigned classes and subjects.
- HEAD_TEACHER has authorized academic and attendance oversight.
- ACCOUNTANT manages permitted invoices and payments.
- SCHOOL_ADMIN has authorized school-wide access.
- RECEPTIONIST has limited admission, guardian and registration access.
- Teachers do not receive detailed financial information.
- Receptionists only see payment status when explicitly authorized.

Frontend route guards are for presentation only. Backend authorization is mandatory.

---

# 8. API Architecture

Base path:

```text
/api/v1
```

API conventions:

- RESTful resources.
- Plural resource names.
- Pydantic validation.
- Consistent response schemas.
- Pagination on collection endpoints.
- Filtering and sorting.
- Explicit authorization.
- OpenAPI documentation.
- RFC 9457 Problem Details error responses.

Example endpoints:

```text
POST   /api/v1/auth/login
POST   /api/v1/auth/refresh
POST   /api/v1/auth/logout
GET    /api/v1/auth/me

GET    /api/v1/students
POST   /api/v1/students
GET    /api/v1/students/{id}
PATCH  /api/v1/students/{id}

GET    /api/v1/academic-years
POST   /api/v1/academic-years
GET    /api/v1/academic-terms

GET    /api/v1/enrollments
POST   /api/v1/enrollments
POST   /api/v1/enrollments/{id}/placements
POST   /api/v1/enrollments/{id}/transfers

GET    /api/v1/timetable
POST   /api/v1/timetable/slots

GET    /api/v1/attendance/sessions
POST   /api/v1/attendance/sessions
POST   /api/v1/attendance/sessions/{id}/submit
POST   /api/v1/attendance/corrections

GET    /api/v1/assessments
POST   /api/v1/assessments
POST   /api/v1/assessments/{id}/submit
POST   /api/v1/assessments/{id}/review
POST   /api/v1/assessments/{id}/publish

GET    /api/v1/invoices
POST   /api/v1/invoices
POST   /api/v1/payments
POST   /api/v1/refunds
POST   /api/v1/payment-reversals

GET    /api/v1/notifications
GET    /api/v1/announcements

GET    /api/v1/reports/students
GET    /api/v1/reports/attendance
GET    /api/v1/reports/academic
GET    /api/v1/reports/report-cards
GET    /api/v1/reports/staff
GET    /api/v1/reports/financial
GET    /api/v1/reports/filters
POST   /api/v1/reports/filters
DELETE /api/v1/reports/filters/{id}
POST   /api/v1/report-exports
GET    /api/v1/report-exports
GET    /api/v1/report-exports/{id}/download
GET    /api/v1/dashboard
```

M-Pesa endpoints are introduced when provider integration is implemented.

FastAPI OpenAPI remains the source of truth for generated TypeScript types. Generated code must not be manually edited.

---

# 9. Frontend Architecture

The frontend uses feature-based organization.

Routes:

```text
/auth
  /login
  /forgot-password
  /reset-password
  /mfa

/app
  /dashboard
  /students
  /guardians
  /staff
  /academics
  /enrollment
  /timetable
  /attendance
  /assessments
  /results
  /finance
  /communications
  /documents
  /reports
  /settings
```

There are no guardian or student portal routes in Version 1.

## 9.1 State management

| State | Technology |
|---|---|
| Server/API data | TanStack Query |
| Authentication UI | Small session store |
| Form state | React Hook Form |
| Validation | Zod |
| Local UI state | React State |
| Authorization | Backend |

Avoid duplicating server data in a global state store.

## 9.2 Role-specific dashboards

**SCHOOL_ADMIN**
- Student and staff statistics.
- Attendance summaries.
- Financial summaries.
- Operational reports.
- Administrative actions.

**HEAD_TEACHER**
- Academic performance.
- Attendance.
- Assessment progress.
- Teacher and class summaries.

**TEACHER**
- Assigned classes and subjects.
- Attendance marking.
- Assessment tasks.
- Student academic records.

**ACCOUNTANT**
- Collections.
- Outstanding balances.
- Invoices.
- Payment allocations and reconciliation.

**RECEPTIONIST**
- Admissions and registration.
- Student and guardian records within permissions.
- Permitted payment status.

Use TanStack Query polling initially. WebSockets are deferred until a genuine requirement emerges.

---

# 10. Background Processing

ARQ workers handle long-running and retryable tasks.

Initial tasks include:

```text
process_notification
generate_report_card
generate_fee_statement
generate_receipt
generate_bulk_reports
expire_report_exports
process_backup_verification
```

Future tasks may include SMS/email delivery and M-Pesa reconciliation.

Reliability requirements:

- Retry with exponential backoff.
- Maximum retry counts.
- Failed-job monitoring.
- Idempotent task handlers.
- Delivery status tracking.
- Graceful worker shutdown.
- Transactional outbox for important business events.

---

# 11. Security and Data Protection

Security is foundational.

## 11.1 Application security

- Argon2id password hashing.
- CSRF protection.
- Strict CORS configuration.
- Input validation.
- Parameterized database operations through SQLAlchemy.
- Rate limiting.
- Secure file upload validation.
- Role and resource-level authorization.
- Secrets management.
- Dependency vulnerability scanning.
- Security event monitoring.
- Session revocation.
- MFA enforcement for SCHOOL_ADMIN.

## 11.2 Student information protection

- Minimum necessary data collection.
- Restricted access to student records.
- Authorized document downloads.
- Redaction of personal information in logs.
- Controlled exports.
- Access auditing.
- Defined retention and deletion policies.
- Encrypted backups.
- Encryption in transit and appropriate encryption at rest.

## 11.3 Kenya data protection considerations

The system must undergo a privacy and compliance review against:

- Kenya Data Protection Act, 2019.
- Applicable data protection regulations.
- Requirements relating to children's personal data.
- Applicable obligations for data controllers and processors.

Privacy, retention, consent and deletion rules must be documented before production use.

---

# 12. Deployment and Operations

## 12.1 Development environment

Docker Compose services:

```text
frontend
backend
postgres
redis
worker
```

Support hot reload, migrations, testing and local environment variables.

## 12.2 Production environment

`deploy/docker-compose.prod.yml` defines:

```text
caddy
api
migrate
postgres
redis
worker
backup
```

Caddy terminates HTTPS, serves the static frontend build from the `caddy` image, and reverse-proxies `/api/*` and `/health` to the API. PostgreSQL and Redis have no published host ports. Security headers and JSON access logs are configured in `deploy/Caddyfile`.

## 12.3 Production process

- Run FastAPI behind Caddy.
- Use Gunicorn with Uvicorn workers (`API_WORKERS`).
- Benchmark worker counts.
- Run Alembic migrations through the one-shot `migrate` Compose service before API and worker start.
- Never run migrations independently in every API worker.
- Use Compose health checks and graceful shutdown.

## 12.4 Backups

- Daily PostgreSQL backups through the `backup` service and `python -m app.cli backup-run`.
- GPG-encrypted off-site copy in a separate S3-compatible bucket or prefix.
- Retention through `BACKUP_RETENTION_DAYS`; records remain in `backup_records`.
- Regular restore drills through `python -m app.cli restore-test` into a temporary `*_restore_test` database, recorded in `restore_test_records`.
- Point-in-time recovery where supported and justified (not configured initially).
- Separate `backup_user` database credentials with read-only data access.
- Initial RPO is the backup interval (24 hours by default); RTO target is 4 hours. See `docs/RUNBOOK.md` for the recovery procedure and review schedule.

## 12.5 Monitoring

Monitor:

- API availability and error rates through `/health` and `/api/v1/health`.
- Response times through structured `http_request` logs with `duration_ms` and `X-Request-ID`.
- Database connections and slow queries.
- Redis memory and queue depth.
- Failed background jobs.
- Payment reconciliation failures.
- Disk and storage capacity.
- Backup completion and verification records.
- Suspicious login activity in `audit_logs` and `login_attempts`.

Use structured JSON logs and centralized error monitoring. Logs must not contain secrets or unnecessary personal data. `app/core/logging.py` redacts sensitive log fields. Alert thresholds and the logging pipeline requirements are documented in `docs/RUNBOOK.md`.

## 12.6 File storage

Uploaded files must not depend on container-local storage.

Use private S3-compatible object storage with:

- Access-controlled downloads.
- File type and size validation.
- Secure storage keys.
- Upload authorization.
- Malware scanning where appropriate.
- Defined retention policies.

---

# 13. Performance and Scalability

The system targets 5,000–10,000 concurrent users, subject to infrastructure capacity and validation.

Optimization strategy:

1. Efficient database queries.
2. Appropriate indexes.
3. Connection pool management.
4. Redis caching for suitable read-heavy data.
5. Background processing.
6. Pagination.
7. Bulk database operations where appropriate.
8. Avoidance of N+1 ORM queries.
9. Optimized dashboard aggregation.
10. Load testing before production scaling.

Initial performance targets:

| Metric | Target |
|---|---|
| Normal API reads | p95 under 500 ms |
| Normal API writes | p95 under 800 ms |
| Dashboard summaries | p95 under 1 second |
| Error rate under target load | Below 1% |
| Background processing | Monitored and recoverable |
| Payment processing | Idempotent and reconcilable |

Targets must be validated under realistic workloads.

---

# 14. Testing Strategy

| Testing layer | Framework |
|---|---|
| Backend unit tests | Pytest |
| Backend integration tests | Pytest + PostgreSQL |
| API tests | HTTPX |
| Frontend unit tests | Vitest |
| Component tests | React Testing Library |
| E2E tests | Playwright |
| Load tests | Locust or k6 |
| Dependency audits | pip-audit + npm audit |

Critical scenarios:

- Unauthenticated users cannot access protected resources.
- A teacher cannot access unauthorized classes or subjects.
- Receptionists cannot access restricted finance information.
- Concurrent enrollment cannot exceed class capacity.
- A student cannot have overlapping active placements.
- Attendance cannot be duplicated for a session.
- Unauthorized attendance corrections are rejected.
- Assessment marks cannot exceed maximum marks.
- Published results cannot be silently modified.
- Unauthorized users cannot publish results.
- Duplicate payment callbacks cannot create duplicate payments.
- Payments cannot be over-allocated.
- Refunds cannot exceed eligible refundable amounts.
- Reversals cannot exceed eligible reversible amounts.
- Refund and reversal allocations reconcile invoice balances.
- Ordinary application operations cannot modify audit history.
- Expired sessions cannot be reused.
- Report and document downloads enforce authorization.

---

# 15. Implementation Roadmap

Development follows the companion `BUILD_PLAN.md`.

The major implementation stages are:

1. Foundation and tooling.
2. Core database infrastructure.
3. Identity, authentication, permissions and audit.
4. School settings and academic structure.
5. People and student/staff records.
6. Enrollment and placement history.
7. Timetable.
8. Attendance.
9. Assessments, grading and results.
10. Financial management.
11. Notifications and announcements.
12. Documents and reports.
13. Security hardening, backups and deployment.

Each phase includes database migrations, backend services, frontend workflows, tests, API documentation and acceptance criteria.

Development follows complete end-to-end workflows rather than disconnected modules.

---

# 16. Architecture Decision Records

| ID | Decision |
|---|---|
| ADR-001 | Monorepo over polyrepo |
| ADR-002 | Modular monolith over microservices |
| ADR-003 | FastAPI over Django |
| ADR-004 | SQLAlchemy 2.0 Async over raw SQL |
| ADR-005 | PostgreSQL as primary database |
| ADR-006 | Redis and ARQ for background processing |
| ADR-007 | Separate people from authentication accounts |
| ADR-008 | Enrollment separated from class placement history |
| ADR-009 | Reusable class sections with year-specific assignments |
| ADR-010 | Full-day attendance in Version 1 |
| ADR-011 | Assessment-level result workflow and administrator publication |
| ADR-012 | Immutable financial history and reversing entries |
| ADR-013 | JWT access tokens with rotating refresh tokens |
| ADR-014 | CSRF protection for cookie authentication |
| ADR-015 | Role-based and resource-level authorization |
| ADR-016 | Generated TypeScript API client |
| ADR-017 | Polling before WebSockets |
| ADR-018 | Controlled database migrations |
| ADR-019 | Selective archival instead of universal soft deletion |
| ADR-020 | Transactional outbox for reliable business events |
| ADR-021 | Private external object storage |
| ADR-022 | Single-school database without tenant IDs |
| ADR-023 | Load testing before claiming concurrency capacity |
| ADR-024 | No guardian/student portal in Version 1 |

---

# 17. Architecture Readiness Checklist

Before implementation begins:

- [x] Core database relationships reviewed and approved.
- [x] Entity relationships and integrity rules approved.
- [x] Module boundaries established.
- [x] Authentication and authorization decisions approved.
- [x] Financial transaction relationships reviewed.
- [x] Academic promotion and transfer workflow approved.
- [x] Attendance and result workflows approved.
- [x] Version 1 scope clarified.
- [ ] Final ERD generated from the approved database design.
- [ ] API conventions and endpoint contracts documented.
- [ ] Docker development environment established.
- [ ] CI pipeline established.
- [ ] Testing strategy implemented.
- [ ] Backup and recovery targets defined.
- [ ] Privacy and security implementation reviewed.

---

# 18. Final Architecture Decision

The School Management System will be implemented as a **modular monolith using React, TypeScript, FastAPI, SQLAlchemy 2.0, PostgreSQL, Redis and ARQ**.

The system will initially serve one school.

The architecture prioritizes:

1. Data integrity.
2. Security and privacy.
3. Academic history preservation.
4. Financial accuracy.
5. Maintainability.
6. Performance.
7. Operational simplicity.
8. Future extensibility.

**Implementation principle:** Build a reliable foundation first, implement one complete business workflow at a time, and introduce complexity only when the requirements justify it.

**Architecture v3.0 — Approved Design.**