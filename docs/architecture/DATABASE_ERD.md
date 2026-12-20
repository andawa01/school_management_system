# School Management System
# Final Consolidated Database ERD Specification

**Version:** 1.0  
**Status:** Approved Database Design  
**Database:** PostgreSQL 16+  
**ORM:** SQLAlchemy 2.0 Async  
**Migrations:** Alembic  
**Architecture:** Single-school modular monolith

---

## 1. Purpose

This document defines the authoritative Entity Relationship Diagram (ERD) and relational database structure for the School Management System.

It consolidates the five approved ERD modules:

1. Identity and academic foundation.
2. Teaching and academic records.
3. Financial management.
4. Communication and documents.
5. Security and system operations.

It also incorporates the eight approved cross-diagram corrections.

The database is designed for one school. It does not implement multi-school tenancy or require a `school_id` column throughout the database.

## 2. Database design principles

- PostgreSQL 16 or later.
- UUID primary keys.
- Explicit foreign-key relationships.
- SQLAlchemy 2.0 asynchronous models.
- Alembic database migrations.
- UTC timestamps using `TIMESTAMPTZ`.
- Financial values using `NUMERIC(12,2)`.
- Historical academic and financial records must be preserved.
- Important business rules must be enforced at database and application levels.
- No universal `deleted_at` column.
- Private external object storage for uploaded files.
- No plaintext storage of passwords, refresh tokens, reset tokens or MFA recovery codes.
- No secrets in application settings tables.

## 3. ERD 1 — Identity and academic foundation

### 3.1 Entity relationship diagram

```mermaid
erDiagram
    PEOPLE ||--o| USERS : "may have account"
    PEOPLE ||--o| STUDENTS : "student profile"
    PEOPLE ||--o| GUARDIANS : "guardian profile"
    PEOPLE ||--o| STAFF : "staff profile"

    USERS ||--o{ USER_ROLE_ASSIGNMENTS : "has"
    ROLES ||--o{ USER_ROLE_ASSIGNMENTS : "assigned through"
    ROLES ||--o{ ROLE_PERMISSIONS : "grants"
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : "included in"

    STUDENTS ||--o{ STUDENT_GUARDIANS : "has"
    GUARDIANS ||--o{ STUDENT_GUARDIANS : "linked to"

    STUDENTS ||--o{ ENROLLMENTS : "enrolled through"
    ACADEMIC_YEARS ||--o{ ENROLLMENTS : "contains"

    ENROLLMENTS ||--o{ CLASS_PLACEMENTS : "has history"
    CLASS_SECTIONS ||--o{ CLASS_PLACEMENTS : "receives"
    GRADE_LEVELS ||--o{ CLASS_SECTIONS : "contains"

    ACADEMIC_YEARS ||--o{ ACADEMIC_TERMS : "contains"

    ACADEMIC_YEARS ||--o{ CLASS_TEACHER_ASSIGNMENTS : "defines"
    CLASS_SECTIONS ||--o{ CLASS_TEACHER_ASSIGNMENTS : "assigned to"
    STAFF ||--o{ CLASS_TEACHER_ASSIGNMENTS : "appointed as"

    ACADEMIC_YEARS ||--o{ CLASS_SUBJECT_ASSIGNMENTS : "defines"
    CLASS_SECTIONS ||--o{ CLASS_SUBJECT_ASSIGNMENTS : "has"
    SUBJECTS ||--o{ CLASS_SUBJECT_ASSIGNMENTS : "covers"
    STAFF ||--o{ CLASS_SUBJECT_ASSIGNMENTS : "teaches"
```

### 3.2 Tables

| Table | Primary key | Important foreign keys |
|---|---|---|
| `people` | `id` | None |
| `users` | `id` | `person_id` → people |
| `roles` | `id` | None |
| `permissions` | `id` | None |
| `user_role_assignments` | `user_id`, `role_id` | users, roles |
| `role_permissions` | `role_id`, `permission_id` | roles, permissions |
| `refresh_tokens` | `id` | Defined in security module |
| `students` | `id` | `person_id` → people |
| `guardians` | `id` | `person_id` → people |
| `student_guardians` | `student_id`, `guardian_id` | students, guardians |
| `staff` | `id` | `person_id` → people |
| `academic_years` | `id` | None |
| `academic_terms` | `id` | `academic_year_id` → academic_years |
| `grade_levels` | `id` | None |
| `class_sections` | `id` | `grade_level_id` → grade_levels |
| `subjects` | `id` | None |
| `rooms` | `id` | None |
| `enrollments` | `id` | students, academic_years |
| `class_placements` | `id` | enrollments, class_sections |
| `class_teacher_assignments` | `id` | academic_years, class_sections, staff |
| `class_subject_assignments` | `id` | academic_years, class_sections, subjects, staff |

### 3.3 Important fields and constraints

**people**
- `id`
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

**users**
- `id`
- `person_id` nullable, unique FK
- `email` unique, case-insensitive
- `password_hash`
- `is_active`
- `email_verified_at` nullable
- `last_login_at` nullable
- timestamps

**students**
- `person_id` unique FK
- `admission_number` unique
- `admission_date`
- `status`

**guardians**
- `person_id` unique FK
- `occupation` nullable

**student_guardians**
- `student_id`
- `guardian_id`
- `relationship`
- `is_primary`
- `is_emergency_contact`
- `receives_notifications`
- timestamps

**staff**
- `person_id` unique FK
- `employee_number` unique
- `job_title`
- `employment_type`
- `employment_status`
- `hire_date`

**academic_years**
- `name` unique
- `start_date`
- `end_date`
- `is_current`
- `status`

**academic_terms**
- `academic_year_id`
- `term_number`
- `start_date`
- `end_date`
- `status`

**class_sections**
- `grade_level_id`
- `name`
- `code` unique
- `capacity`
- `is_active`

Class sections are reusable and do not have `academic_year_id`, `class_teacher_id` or `room_name`.

**enrollments**
- `student_id`
- `academic_year_id`
- `enrollment_date`
- `status`
- `notes`

Unique constraint: `(student_id, academic_year_id)`.

**class_placements**
- `enrollment_id`
- `class_section_id`
- `start_date`
- `end_date` nullable
- `reason`
- `notes`

A student can have multiple historical placements, but cannot have overlapping active placements.

## 4. ERD 2 — Teaching and academic records

### 4.1 Entity relationship diagram

```mermaid
erDiagram
    CLASS_SUBJECT_ASSIGNMENTS ||--o{ TIMETABLE_SLOTS : "scheduled in"
    ROOMS o|--o{ TIMETABLE_SLOTS : "hosts"

    ACADEMIC_YEARS ||--o{ ATTENDANCE_SESSIONS : "contains"
    ACADEMIC_TERMS ||--o{ ATTENDANCE_SESSIONS : "groups"
    CLASS_SECTIONS ||--o{ ATTENDANCE_SESSIONS : "holds"
    USERS ||--o{ ATTENDANCE_SESSIONS : "records"

    ATTENDANCE_SESSIONS ||--o{ ATTENDANCE_RECORDS : "contains"
    STUDENTS ||--o{ ATTENDANCE_RECORDS : "has"
    USERS ||--o{ ATTENDANCE_RECORDS : "enters"

    ATTENDANCE_RECORDS ||--o{ ATTENDANCE_CORRECTION_REQUESTS : "may be corrected"

    CLASS_SUBJECT_ASSIGNMENTS ||--o{ ASSESSMENTS : "authorizes"
    ACADEMIC_TERMS ||--o{ ASSESSMENTS : "contains"
    GRADING_SCALES ||--o{ ASSESSMENTS : "uses"

    ASSESSMENTS ||--o{ EXAM_RESULTS : "produces"
    STUDENTS ||--o{ EXAM_RESULTS : "receives"

    GRADING_SCALES ||--|{ GRADING_SCALE_LEVELS : "defines"

    EXAM_RESULTS ||--o{ RESULT_CORRECTION_REQUESTS : "may be corrected"
    EXAM_RESULTS ||--o{ RESULT_REVISIONS : "has history"
```

### 4.2 Tables

| Table | Primary key | Important foreign keys |
|---|---|---|
| `timetable_slots` | `id` | class_subject_assignments, rooms |
| `attendance_sessions` | `id` | academic_years, academic_terms, class_sections, users |
| `attendance_records` | `id` | attendance_sessions, students, users |
| `attendance_correction_requests` | `id` | attendance_records, users |
| `assessments` | `id` | class_subject_assignments, academic_terms, grading_scales, users |
| `exam_results` | `id` | assessments, students, users |
| `grading_scales` | `id` | None |
| `grading_scale_levels` | `id` | grading_scales |
| `result_correction_requests` | `id` | exam_results, users |
| `result_revisions` | `id` | exam_results, users |

### 4.3 Important fields and constraints

**timetable_slots**
- `class_subject_assignment_id`
- `room_id` nullable
- `day_of_week`
- `start_time`
- `end_time`
- `effective_from`
- `effective_to` nullable

**attendance_sessions**
- `academic_year_id`
- `academic_term_id`
- `class_section_id`
- `attendance_date`
- `session_type`
- `taken_by`
- `status`
- `submitted_at`
- `locked_at`

Version 1 supports one `FULL_DAY` session per class/date.

**attendance_records**
- `attendance_session_id`
- `student_id`
- `status`
- `arrival_time` nullable
- `remarks` nullable
- `recorded_by`

Unique constraint: `(attendance_session_id, student_id)`.

**attendance_correction_requests**
- `attendance_record_id`
- `requested_by`
- `original_status`
- `proposed_status`
- `reason`
- `review_status`
- `reviewed_by` nullable
- `review_comment` nullable
- `reviewed_at` nullable

If corrections include arrival time or remarks, those before-and-after values must also be retained.

**assessments**
- `class_subject_assignment_id`
- `academic_term_id`
- `grading_scale_id`
- `title`
- `assessment_type`
- `assessment_date`
- `maximum_marks`
- `weight_percentage` nullable
- `operational_status`
- `workflow_status`
- `created_by`
- `submitted_by` nullable
- `submitted_at` nullable
- `reviewed_by` nullable
- `reviewed_at` nullable
- `review_comment` nullable
- `published_by` nullable
- `published_at` nullable

Operational status and result workflow status must be separate.

Workflow statuses include:
- `NOT_SUBMITTED`
- `SUBMITTED`
- `RETURNED`
- `APPROVED`
- `PUBLISHED`

**exam_results**
- `assessment_id`
- `student_id`
- `marks_obtained`
- `grade_snapshot`
- `points_snapshot`
- `remarks`
- `entered_by`

Unique constraint: `(assessment_id, student_id)`.

**grading_scales** and **grading_scale_levels**

Grading scales are versioned. Once used for published results, historical grade calculations must not be changed retrospectively.

**result_correction_requests**
- `exam_result_id`
- `requested_by`
- `original_marks`
- `proposed_marks`
- `reason`
- `status`
- `reviewed_by`
- `review_comment`
- `reviewed_at`

**result_revisions**
- `exam_result_id`
- `previous_marks`
- `new_marks`
- `previous_grade`
- `new_grade`
- `previous_points`
- `new_points`
- `reason`
- `authorized_by`
- `created_at`

This is the permanent history of actual authorized changes.

## 5. ERD 3 — Financial management

### 5.1 Entity relationship diagram

```mermaid
erDiagram
    ACADEMIC_YEARS ||--o{ FEE_STRUCTURES : "defines"
    GRADE_LEVELS ||--o{ FEE_STRUCTURES : "applies to"
    FEE_STRUCTURES ||--|{ FEE_STRUCTURE_ITEMS : "contains"
    FEE_CATEGORIES ||--o{ FEE_STRUCTURE_ITEMS : "categorizes"
    ACADEMIC_TERMS o|--o{ FEE_STRUCTURE_ITEMS : "may apply to"

    STUDENTS ||--o{ INVOICES : "receives"
    ENROLLMENTS ||--o{ INVOICES : "relates to"
    ACADEMIC_YEARS ||--o{ INVOICES : "covers"
    ACADEMIC_TERMS o|--o{ INVOICES : "may cover"

    INVOICES ||--|{ INVOICE_ITEMS : "contains"
    INVOICES ||--o{ INVOICE_ADJUSTMENTS : "has"

    STUDENTS ||--o{ FEE_DISCOUNTS : "receives"

    STUDENTS ||--o{ PAYMENTS : "makes"
    PAYMENT_METHODS ||--o{ PAYMENTS : "uses"
    PAYMENTS ||--o{ PAYMENT_ALLOCATIONS : "allocated through"
    INVOICES ||--o{ PAYMENT_ALLOCATIONS : "receives"

    PAYMENTS ||--o{ PAYMENT_TRANSACTIONS : "has events"
    PAYMENTS ||--o{ REFUNDS : "may have"
    REFUNDS ||--o{ REFUND_ALLOCATIONS : "reverses allocation"
    PAYMENT_ALLOCATIONS ||--o{ REFUND_ALLOCATIONS : "affected by"

    PAYMENTS ||--o{ PAYMENT_ADJUSTMENT_REQUESTS : "may require"
    PAYMENT_ADJUSTMENT_REQUESTS ||--o{ PAYMENT_REVERSALS : "authorizes"
    PAYMENTS ||--o{ PAYMENT_REVERSALS : "may be reversed"
    PAYMENT_REVERSALS ||--o{ PAYMENT_REVERSAL_ALLOCATIONS : "reverses allocation"
    PAYMENT_ALLOCATIONS ||--o{ PAYMENT_REVERSAL_ALLOCATIONS : "affected by"
```

### 5.2 Tables

| Table | Primary key | Important foreign keys |
|---|---|---|
| `fee_categories` | `id` | None |
| `fee_structures` | `id` | academic_years, grade_levels, users |
| `fee_structure_items` | `id` | fee_structures, fee_categories, academic_terms |
| `invoices` | `id` | students, enrollments, academic_years, academic_terms, users |
| `invoice_items` | `id` | invoices, fee_categories |
| `invoice_adjustments` | `id` | invoices, users |
| `fee_discounts` | `id` | students, academic_years, academic_terms, users |
| `payment_methods` | `id` | None |
| `payments` | `id` | students, payment_methods, users |
| `payment_allocations` | `id` | payments, invoices |
| `payment_transactions` | `id` | payments nullable |
| `refunds` | `id` | payments, users |
| `refund_allocations` | `id` | refunds, payment_allocations |
| `payment_adjustment_requests` | `id` | payments, users |
| `payment_reversals` | `id` | payments, payment_adjustment_requests, users |
| `payment_reversal_allocations` | `id` | payment_reversals, payment_allocations |

### 5.3 Financial rules

**Fee structures**

A fee structure belongs to one academic year and grade level. Its items can represent annual fees or term-specific charges.

A term-specific item must reference a term within the fee structure's academic year.

**Invoices**

An invoice contains:
- `student_id`
- `enrollment_id`
- `academic_year_id`
- `academic_term_id` nullable
- `invoice_number`
- `issue_date`
- `due_date`
- `total_amount`
- `status`
- `issued_by`
- `issued_at`

The invoice, enrollment, student, academic year and optional term must agree.

An annual invoice can have no term. A term-specific invoice must reference a term belonging to the invoice's academic year.

**Invoice items**

Invoice items preserve the original charge description, quantity, unit amount and total amount.

Changes to fee structures must not modify issued invoices.

**Invoice adjustments**

Supported adjustment types:
- `DISCOUNT`
- `CREDIT`
- `ADDITIONAL_CHARGE`

Each adjustment retains its amount, reason, requester and approver.

**Fee discounts**

Supported discount types:
- `PERCENTAGE`
- `FIXED_AMOUNT`

Use `discount_value`; percentage values must be between 0 and 100. Fixed amounts use the school's currency. Applied discounts are recorded through invoice adjustments.

**Payments**

Payments retain:
- Student
- Unique internal payment reference
- Amount
- Payment method
- External transaction reference, where applicable
- Payment date
- Recording user
- Status

Statuses:
- `PENDING`
- `COMPLETED`
- `PARTIALLY_REVERSED`
- `REVERSED`
- `FAILED`

**Payment allocations**

A payment can be allocated across multiple invoices, and an invoice can receive multiple payments.

A payment must belong to the same student as the invoice to which it is allocated.

**Refunds and reversals**

Refunds and reversals are separate financial events.

A refund returns money. A reversal invalidates or corrects a previously recorded payment.

The original allocation is never silently overwritten.

The following additional tables are mandatory:

- `refund_allocations`
- `payment_reversals`
- `payment_reversal_allocations`

For every original payment allocation:

Refunded allocation amounts plus reversed allocation amounts must never exceed the original allocation amount.

Total refunds plus total reversals must never exceed the original payment amount.

These checks must be transaction-safe.

An unallocated payment can still be refunded or reversed without an allocation record.

**Payment transactions**

This table supports future M-Pesa integration through provider references, idempotency keys, external transaction IDs and provider response metadata.

**Financial calculations**

Invoice balances are derived from:
- Original invoice charges.
- Approved invoice adjustments.
- Valid payment allocations.
- Refunds and reversals affecting those allocations.

Do not use an independently editable invoice balance as the authoritative financial value.

## 6. ERD 4 — Communication and documents

### 6.1 Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o{ NOTIFICATIONS : "receives"
    NOTIFICATION_TEMPLATES o|--o{ NOTIFICATIONS : "may use"
    USERS ||--o{ NOTIFICATION_PREFERENCES : "sets"
    NOTIFICATION_OUTBOX o|--o{ NOTIFICATIONS : "produces"
    NOTIFICATIONS ||--o{ NOTIFICATION_DELIVERY_ATTEMPTS : "has attempts"

    USERS ||--o{ ANNOUNCEMENTS : "creates"
    ANNOUNCEMENTS ||--o{ ANNOUNCEMENT_AUDIENCES : "targets"

    USERS ||--o{ ACADEMIC_EVENTS : "creates"
    ACADEMIC_TERMS o|--o{ ACADEMIC_EVENTS : "may relate to"

    USERS ||--o{ STORED_FILES : "uploads"
    STORED_FILES ||--o{ STUDENT_DOCUMENTS : "referenced by"
    STUDENTS ||--o{ STUDENT_DOCUMENTS : "has"
    STORED_FILES ||--o{ STAFF_DOCUMENTS : "referenced by"
    STAFF ||--o{ STAFF_DOCUMENTS : "has"

    USERS ||--o{ REPORT_EXPORTS : "requests"
    STORED_FILES o|--o{ REPORT_EXPORTS : "stores output"
    USERS ||--o{ SAVED_REPORT_FILTERS : "saves"
```

### 6.2 Tables

| Table | Primary key | Important foreign keys |
|---|---|---|
| `notification_templates` | `id` | None |
| `notifications` | `id` | users, notification_templates nullable, notification_outbox nullable |
| `notification_preferences` | `id` | users |
| `notification_outbox` | `id` | None |
| `notification_delivery_attempts` | `id` | notifications |
| `announcements` | `id` | users |
| `announcement_audiences` | `announcement_id`, `audience_type` | announcements |
| `academic_events` | `id` | academic_terms nullable, users |
| `stored_files` | `id` | users |
| `student_documents` | `id` | students, stored_files, users |
| `staff_documents` | `id` | staff, stored_files, users |
| `report_exports` | `id` | users, stored_files nullable |
| `saved_report_filters` | `id` | users |

### 6.3 Important fields and rules

**Notifications**

- `recipient_user_id`
- `template_id` nullable
- `outbox_event_id` nullable
- `title`
- `message`
- `channel`
- `delivery_status`
- `related_entity_type`
- `related_entity_id`
- `sent_at`
- `read_at`
- `created_at`

Delivery status and read status are separate.

Version 1 uses in-system staff notifications. SMS and email are deferred.

**Notification preferences**

Unique `(user_id, channel)`.

**Notification outbox**

- `event_type`
- `event_id` nullable
- `idempotency_key` unique
- `payload`
- `status`
- `attempts`
- `available_at`
- `processed_at`
- `last_error` nullable
- `created_at`

One outbox event can produce multiple notifications. Each intended recipient/channel delivery must be protected against duplication.

The outbox record must be written in the same database transaction as its originating business event.

**Announcements**

Supported statuses:
- `DRAFT`
- `PUBLISHED`
- `ARCHIVED`

Audiences are stored in `announcement_audiences`.

Version 1 audiences are staff-only.

**Academic events**

- Optional academic term
- Title and description
- Event type
- Start and end timestamps
- All-day flag
- Location
- Audience
- Status
- Creator

Recurring events are deferred.

**Stored files**

- `original_filename`
- `storage_key` unique
- `mime_type`
- `file_size`
- `checksum` nullable
- `uploaded_by`
- `created_at`

Actual files reside in private external object storage. PostgreSQL stores metadata.

**Student and staff documents**

Each record references `stored_files`. File access is authorized by the backend.

**Report exports**

- `report_type`
- `file_format`
- `generated_by`
- `status`
- `stored_file_id` nullable
- `filter_config`
- `error_message`
- `requested_at`
- `completed_at`
- `expires_at`

Formats: PDF, XLSX and CSV.

Saved filters are optional for Version 1.

## 7. ERD 5 — Security and system operations

### 7.1 Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o{ USER_SESSIONS : "opens"
    USER_SESSIONS ||--o{ REFRESH_TOKENS : "contains"

    USERS ||--o{ USER_MFA_METHODS : "configures"
    USERS ||--o{ MFA_RECOVERY_CODES : "receives"

    USERS ||--o{ PASSWORD_RESET_TOKENS : "requests"
    USERS o|--o{ LOGIN_ATTEMPTS : "may be associated with"
    USERS o|--o{ AUDIT_LOGS : "performs"

    USERS o|--o{ SYSTEM_SETTINGS : "updates"
    STORED_FILES o|--o| SCHOOL_SETTINGS : "school logo"

    USERS o|--o{ BACKUP_RECORDS : "initiates"
    BACKUP_RECORDS ||--o{ RESTORE_TEST_RECORDS : "tested through"
    USERS ||--o{ RESTORE_TEST_RECORDS : "tests"
```

### 7.2 Tables

| Table | Primary key | Important foreign keys |
|---|---|---|
| `user_sessions` | `id` | users |
| `refresh_tokens` | `id` | user_sessions |
| `user_mfa_methods` | `id` | users |
| `mfa_recovery_codes` | `id` | users |
| `password_reset_tokens` | `id` | users |
| `login_attempts` | `id` | users nullable |
| `audit_logs` | `id` | users nullable |
| `school_settings` | `id` | stored_files nullable |
| `system_settings` | `id` | users nullable |
| `backup_records` | `id` | users nullable |
| `restore_test_records` | `id` | backup_records, users |
| `background_job_failures` | `id` | No mandatory user relationship |

### 7.3 Important fields and rules

**user_sessions**

- `user_id`
- `token_family_id` unique
- `ip_address`
- `user_agent`
- `last_activity_at`
- `expires_at`
- `revoked_at`
- `revocation_reason`
- `created_at`

**refresh_tokens**

- `session_id`
- `token_hash` unique
- `expires_at`
- `revoked_at`
- `replaced_by_id` nullable self-reference
- `created_at`

The session is the authoritative owner of the token family. Do not duplicate its user or token-family ownership unnecessarily in refresh tokens.

**MFA**

`user_mfa_methods` stores encrypted secrets, method type, enabled status and verification time.

`mfa_recovery_codes` stores hashes, usage timestamps and user ownership.

**Password reset tokens**

Tokens are hashed, single-use and expiring.

**Login attempts**

Include email, IP address, success status, attempt timestamp and nullable `user_id`.

Unknown account attempts must still be recorded.

**Audit logs**

- `actor_user_id` nullable
- `actor_type` (`USER` or `SYSTEM`)
- `actor_source` nullable
- `action`
- `entity_type`
- `entity_id` nullable
- `before_data`
- `after_data`
- `ip_address`
- `user_agent`
- `created_at`

Audit records are append-only through normal application operations.

**School settings**

One school profile stores school name, school code, logo reference, address, contact details, currency and timezone.

The school logo references `stored_files`.

The table must enforce a single school-settings record.

**System settings**

Stores operational application settings as key/value records. It must not contain deployment secrets.

**Backup records**

Track backup type, storage reference, status, file size, checksum and lifecycle timestamps.

**Restore test records**

Track backup restoration tests, test results, tester and notes.

**Background job failures**

Optional operational tracking. Redis and ARQ remain responsible for queue execution.

## 8. Consolidated cross-module relationships

The following relationships are shared across modules and must be implemented consistently.

| Source | Target | Relationship |
|---|---|---|
| `people` | `users` | Optional one-to-one |
| `people` | `students` | Optional one-to-one |
| `people` | `guardians` | Optional one-to-one |
| `people` | `staff` | Optional one-to-one |
| `academic_years` | `academic_terms` | One-to-many |
| `academic_years` | `enrollments` | One-to-many |
| `academic_years` | `fee_structures` | One-to-many |
| `class_sections` | `class_placements` | One-to-many |
| `class_subject_assignments` | `timetable_slots` | One-to-many |
| `class_subject_assignments` | `assessments` | One-to-many |
| `academic_terms` | `assessments` | One-to-many |
| `students` | `attendance_records` | One-to-many |
| `students` | `exam_results` | One-to-many |
| `students` | `invoices` | One-to-many |
| `students` | `payments` | One-to-many |
| `payments` | `payment_allocations` | One-to-many |
| `payment_allocations` | `refund_allocations` | One-to-many |
| `payment_allocations` | `payment_reversal_allocations` | One-to-many |
| `users` | `notifications` | One-to-many |
| `notification_outbox` | `notifications` | One-to-many |
| `stored_files` | `student_documents` | One-to-many |
| `stored_files` | `staff_documents` | One-to-many |
| `stored_files` | `report_exports` | One-to-many |
| `stored_files` | `school_settings` | Optional one-to-one |
| `users` | `audit_logs` | Optional one-to-many |
| `users` | `user_sessions` | One-to-many |
| `user_sessions` | `refresh_tokens` | One-to-many |

## 9. Mandatory database integrity rules

### 9.1 Identity and academic structure

- Case-insensitive unique user email.
- Unique student admission number.
- Unique employee number.
- Unique student enrollment per academic year.
- Unique student/guardian relationship.
- At most one primary guardian per student.
- At most one current academic year.
- Unique term number within academic year.
- Academic term dates must fall within the academic year.
- Class placements cannot overlap for the same enrollment.
- A student cannot have two simultaneous active class placements.
- Class capacity must be positive when specified.

### 9.2 Teaching and academic records

- Unique attendance session per class/date for `FULL_DAY`.
- Unique attendance record per student/session.
- Student must have a valid placement in the class on attendance date.
- Teacher must have a valid class-subject assignment.
- Timetable must not overlap for the same class, teacher or room.
- Unique result per assessment/student.
- Marks cannot be negative or exceed maximum marks.
- Grading levels cannot overlap.
- Published results cannot be silently modified.
- Corrections require authorization and permanent revision history.

### 9.3 Financial management

- Unique invoice number.
- Unique payment reference.
- Unique refund reference.
- Correct student/enrollment/year/term relationships.
- Payment must belong to the same student as the invoice it settles.
- Allocations cannot exceed available payment value.
- Refunds cannot exceed refundable payment value.
- Reversals cannot exceed reversible payment value.
- Refund and reversal allocations together cannot exceed original allocation value.
- Financial amounts use decimal precision, never floating-point storage.
- Issued invoice lines are immutable snapshots.
- Financial history cannot be silently deleted.

### 9.4 Communication and files

- Unique notification preference per user/channel.
- Unique delivery attempt number per notification.
- Unique outbox idempotency key.
- Duplicate notifications prevented on retries.
- Announcement audience uniqueness.
- Event end must not precede event start.
- Unique storage key.
- Files cannot be physically deleted while referenced.
- Report exports must obey user permissions.

### 9.5 Security and operations

- Refresh token hashes are unique.
- Password reset token hashes are unique.
- Refresh tokens belong to valid sessions.
- Session revocation invalidates its refresh-token family.
- Recovery codes are hashed and single-use.
- School settings enforce one active profile.
- Audit logs are append-only.
- Backup records track verification and restore testing.
- Secrets never appear in settings or audit payloads.

## 10. Database implementation standards

### Primary keys

Use UUID primary keys consistently.

### Foreign keys

Every relationship must have an explicit foreign key and deliberate deletion behaviour.

Avoid cascading deletion of important historical records.

Use restricted deletion or controlled archival for academic, financial and audit history.

### Timestamps

Use timezone-aware `TIMESTAMPTZ` values, storing timestamps in UTC.

### Money

Use `NUMERIC(12,2)` for KES amounts.

Never use floating-point types for financial calculations.

### Indexes

Create indexes for:
- Foreign-key columns frequently used in joins.
- Frequently searched student admission numbers.
- User email.
- Invoice and payment references.
- Attendance dates and class/session relationships.
- Assessment and result lookup.
- Notification recipient/status.
- File storage keys.
- Audit entity and timestamp searches.
- Session and token lookup.

Use partial unique indexes where required, such as one current academic year and one primary guardian per student.

### Transaction boundaries

Use database transactions for:
- Enrollment and class placement.
- Class transfers.
- Attendance submission.
- Result submission and publication.
- Payment recording and allocation.
- Refunds and reversals.
- Notification outbox creation.
- Session and refresh-token rotation.

Use PostgreSQL locking and constraints for operations where concurrent requests could otherwise overbook capacity or exceed financial limits.

### Deletion and retention

Do not introduce a universal `deleted_at`.

Use domain-specific statuses and archival policies.

Financial records, published academic records and audit history must be preserved according to the school's retention requirements.

## 11. Version 1 scope boundaries

The database design supports the following initial scope:

- One school.
- Five initial application roles: `SCHOOL_ADMIN`, `HEAD_TEACHER`, `TEACHER`, `ACCOUNTANT`, `RECEPTIONIST`.
- No guardian or student login portal.
- No public staff registration.
- Secure one-time administrator bootstrap.
- Full-day attendance sessions.
- Administrator-reviewed result publication.
- Manual payment recording.
- Schema prepared for future M-Pesa integration.
- In-system staff notifications.
- One-time academic calendar events.
- Private student and staff document storage.
- PDF, Excel and CSV report exports.
- Administrator-managed academic-year rollover.
- Manual promotion and class placement decisions.

Future features such as guardian portals, student portals, automated SMS/email, recurring calendar events and additional attendance session types must not be treated as Version 1 requirements.

## 12. Final implementation sequence

The implementation should follow this order:

1. Identity, people, users, roles and permissions.
2. Academic years, terms, grade levels, class sections, subjects and rooms.
3. Student enrollment and class placement.
4. Staff assignments and timetables.
5. Attendance.
6. Grading scales, assessments and results.
7. Fee structures, invoices and adjustments.
8. Payments, allocations, refunds and reversals.
9. Notifications, announcements and calendar events.
10. Stored files and report exports.
11. Sessions, MFA, audit and system settings.
12. Backup and operational tracking.

Each group should be implemented with SQLAlchemy models, Alembic migrations, database constraints and automated tests before moving to dependent groups.

## 13. Approval status

All five ERD modules and eight cross-diagram corrections have been approved.

This document is the consolidated database design reference for the School Management System.

**Next phase:** Review the consolidated ERD, then prepare the SQLAlchemy model structure and Alembic migration strategy. No production database changes should be made until the model design and migration plan have been reviewed.
