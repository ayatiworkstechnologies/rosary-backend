# Historical baseline schema

## Evidence and scope

The frozen baseline is the model snapshot at Git commit `045d7fd3b7d5c846f2b5e0760575cf40391e9b19` (2026-09-30), the parent of the commit that introduced Alembic (`1a3dd9a`, 2026-10-06). It contains **16** tables. Earlier reports incorrectly counted `notifications` as a seventeenth baseline table; it is introduced by the subsequent Alembic migration and is excluded.

Evidence was produced by importing only that detached Git worktree's model registry and compiling `Base.metadata.sorted_tables` for the MySQL dialect. This document deliberately does not use current ORM metadata. The historic `app/models/__init__.py` is also the creation source: it explicitly called `Base.metadata.create_all(bind=engine)` after importing these models.

Confidence is **high** for table/column/type/PK/FK/unique definitions below because they are compiler output from that frozen source. Index detail is **medium** where the model declared `index=True`; the historical compiler output and model source should be retained as the authoritative evidence before release DDL is approved.

## Frozen table inventory

`PK` is `id INTEGER AUTO_INCREMENT`. `created_at`/`updated_at` defaults shown as `now()` are historical SQLAlchemy server defaults.

| Table | Historical columns | Keys, constraints, and relationships | Source/confidence |
| --- | --- | --- | --- |
| `users` | `id`, `name VARCHAR(150) NOT NULL`, `username VARCHAR(100) NOT NULL`, `email VARCHAR(150) NULL`, `password_hash VARCHAR(255) NOT NULL`, `role VARCHAR(30) NOT NULL`, `is_active BOOL NULL`, `created_at DATETIME DEFAULT now()` | PK `id`; referenced by staff/parent/content tables. Does **not** include `email_verified_at`, `email_notifications_enabled`, or `auth_version`. | `app/models/user.py` at `045d7fd`; high |
| `school_classes` | `id`, `name VARCHAR(50) NOT NULL`, `section VARCHAR(20) NOT NULL`, `academic_year VARCHAR(20) NOT NULL`, `is_active BOOL NOT NULL` | PK; referenced by students, content, attendance, exams. | `school_class.py`; high |
| `students` | `id`, `admission_no VARCHAR(50) NOT NULL`, `roll_no VARCHAR(20) NULL`, `full_name VARCHAR(150) NOT NULL`, `date_of_birth DATE NULL`, `gender VARCHAR(20) NULL`, `class_id INTEGER NULL`, `is_active BOOL NOT NULL` | FK `class_id -> school_classes.id ON DELETE SET NULL`. | `student.py`; high |
| `teacher_profiles` | `id`, `user_id INTEGER NOT NULL`, `employee_id VARCHAR(50) NOT NULL`, `date_of_birth DATE NULL`, `gender VARCHAR(20) NULL`, `phone VARCHAR(30) NULL`, `designation VARCHAR(100) NULL`, `department VARCHAR(100) NULL`, `qualification VARCHAR(200) NULL`, `specialization VARCHAR(150) NULL`, `experience_years INTEGER NULL`, `joining_date DATE NULL`, `profile_image_url VARCHAR(500) NULL`, timestamps | FK `user_id -> users.id CASCADE`. | `teacher_profile.py`; high |
| `parent_profiles` | `id`, `user_id INTEGER NOT NULL`, `phone VARCHAR(30) NULL`, `alternate_phone VARCHAR(30) NULL`, `occupation VARCHAR(150) NULL`, `address TEXT NULL`, `city/state VARCHAR(100) NULL`, `pincode VARCHAR(20) NULL`, `profile_image_url VARCHAR(500) NULL`, timestamps | FK `user_id -> users.id CASCADE`. | `parent_profile.py`; high |
| `teacher_classes` | `id`, `teacher_user_id INTEGER NOT NULL`, `class_id INTEGER NOT NULL`, `subject VARCHAR(100) NULL`, `is_class_teacher BOOL NOT NULL` | Unique `(teacher_user_id, class_id, subject)`; FKs to `users` and `school_classes`, both CASCADE. | `teacher_class.py`; high |
| `parent_students` | `id`, `parent_user_id INTEGER NOT NULL`, `student_id INTEGER NOT NULL`, `relationship VARCHAR(50) NULL`, `created_at DATETIME DEFAULT now()` | Unique `(parent_user_id, student_id)`; FKs to `users` and `students`, both CASCADE. | `parent_student.py`; high |
| `attendance` | `id`, `student_id INTEGER NOT NULL`, `class_id INTEGER NOT NULL`, `attendance_date DATE NOT NULL`, `status VARCHAR(20) NOT NULL`, `remarks TEXT NULL`, `marked_by INTEGER NULL`, timestamps | Unique `(student_id, attendance_date)`; student/class CASCADE; `marked_by -> users SET NULL`. | `attendance.py`; high |
| `homework` | `id`, `class_id INTEGER NOT NULL`, `teacher_user_id INTEGER NOT NULL`, `subject VARCHAR(100) NOT NULL`, `title VARCHAR(200) NOT NULL`, `description TEXT NULL`, `assigned_date/due_date DATE NOT NULL`, `attachment_url VARCHAR(500) NULL`, `is_active BOOL NOT NULL`, timestamps | FKs to class and teacher user, CASCADE. | `homework.py`; high |
| `exams` | `id`, `name VARCHAR(150) NOT NULL`, `academic_year VARCHAR(20) NOT NULL`, `start_date/end_date DATE NULL`, `is_active BOOL NOT NULL`, `created_at DATETIME DEFAULT now()` | PK. Does **not** include later `results_published`. | `exam.py`; high |
| `exam_schedules` | `id`, `exam_id/class_id INTEGER NOT NULL`, `subject VARCHAR(100) NOT NULL`, `exam_date DATE NOT NULL`, `start_time/end_time TIME NOT NULL`, `room VARCHAR(100) NULL`, `instructions VARCHAR(500) NULL`, timestamps | Unique `(exam_id, class_id, subject, exam_date)`; exam/class CASCADE. | `exam_schedule.py`; high |
| `student_results` | `id`, `student_id/class_id/exam_id INTEGER NOT NULL`, `teacher_user_id INTEGER NULL`, `subject VARCHAR(100) NOT NULL`, `max_marks NUMERIC(6,2) NOT NULL`, `obtained_marks NUMERIC(6,2) NULL`, `result_status VARCHAR(20) NOT NULL DEFAULT 'PRESENT'`, `grade VARCHAR(10) NULL`, `remarks TEXT NULL`, timestamps | Unique `(student_id, exam_id, subject)`; student/class/exam CASCADE; teacher `SET NULL`. | `student_result.py`; high |
| `circulars` | `id`, `title VARCHAR(250) NOT NULL`, `category VARCHAR(100) NOT NULL`, `description TEXT NULL`, `published_date DATE NOT NULL`, `audience VARCHAR(30) NOT NULL`, `class_id INTEGER NULL`, `attachment_url VARCHAR(500) NULL`, `created_by INTEGER NULL`, `is_active BOOL NOT NULL`, timestamps | class CASCADE; creator `users SET NULL`. | `circular.py`; high |
| `school_events` | `id`, `title VARCHAR(250) NOT NULL`, `event_type VARCHAR(50) NOT NULL`, `description TEXT NULL`, `start_date DATE NOT NULL`, optional end date/time/location, `audience VARCHAR(30) NOT NULL`, optional class/creator, `is_active BOOL NOT NULL`, timestamps | class CASCADE; creator `users SET NULL`. | `school_event.py`; high |
| `student_fees` | `id`, `student_id INTEGER NOT NULL`, `academic_year VARCHAR(20) NOT NULL`, `fee_title VARCHAR(150) NOT NULL`, `fee_type VARCHAR(50) NOT NULL`, `amount/paid_amount NUMERIC(10,2) NOT NULL`, due/paid dates, receipt/payment/remarks, `is_active BOOL NOT NULL`, timestamps | student CASCADE. | `student_fee.py`; high |
| `download_forms` | `id`, `title VARCHAR(200) NOT NULL`, `category VARCHAR(100) NOT NULL`, `description TEXT NULL`, `audience VARCHAR(30) NOT NULL`, `class_id INTEGER NULL`, `file_name VARCHAR(255) NOT NULL`, `file_url VARCHAR(500) NOT NULL`, `published_date DATE NOT NULL`, `is_active BOOL NOT NULL`, timestamps | class CASCADE. | `download_form.py`; high |

## Excluded future changes

- `notifications` is introduced by `9c6c25f1cda7` and is not baseline.
- `exams.results_published` is introduced by `c37b0e63a001`.
- `users.email_verified_at`, `users.email_notifications_enabled`, `email_notification_batches`, and `email_deliveries` are introduced by `e4a1b2c3d4e5`.
- `email_verification_tokens` is introduced by `f5b2c3d4e5f6`.
- `email_suppressions` and the operational-email batch columns are introduced by `a7b8c9d0e1f2`.
- `users.auth_version` and `password_reset_tokens` are introduced by `c8d9e0f1a2b3`.

## Safe bootstrap strategy

Do **not** edit or rerun the applied `6f31cdd8d471` revision. The safe fresh-install design is a separately versioned, reviewed baseline-DDL/bootstrap command that:

1. Refuses a non-empty schema or any schema already containing `alembic_version`/baseline tables.
2. Applies a frozen SQL artifact reconstructed from the inventory above, not `Base.metadata.create_all()`.
3. Verifies every baseline table, FK, unique constraint, and historical index.
4. Records the explicit bootstrap provenance and only then establishes the baseline revision state as part of that audited command.
5. Runs the existing later Alembic revisions normally, with no production-startup table creation.

Before implementation, the table-level index list and exact server-default SQL should be reviewed against a retained historical MySQL schema or DDL dump if one becomes available. The current evidence supports reconstruction, but it does not justify silently changing the deployed Alembic baseline revision.

## Fidelity review (2026-12-16)

The complete historical metadata comparison found **no discrepancy** with the 17-table inventory. Every table has an integer auto-increment primary key named `id`; all historical foreign keys have an explicit `ON DELETE` action shown in the inventory, and none declares `ON UPDATE`.

### Named indexes from frozen metadata

| Table | Indexes |
| --- | --- |
| `users` | `ix_users_id`; unique `ix_users_username`, `ix_users_email` |
| `school_classes` | `ix_school_classes_id` |
| `students` | `ix_students_id`, `ix_students_class_id`; unique `ix_students_admission_no` |
| `teacher_profiles` | `ix_teacher_profiles_id`; unique `ix_teacher_profiles_user_id`, `ix_teacher_profiles_employee_id` |
| `parent_profiles` | `ix_parent_profiles_id`; unique `ix_parent_profiles_user_id` |
| `teacher_classes` | `ix_teacher_classes_id`, `ix_teacher_classes_teacher_user_id`, `ix_teacher_classes_class_id` |
| `parent_students` | `ix_parent_students_id`, `ix_parent_students_parent_user_id`, `ix_parent_students_student_id` |
| `attendance` | `ix_attendance_id`, `ix_attendance_student_id`, `ix_attendance_class_id`, `ix_attendance_attendance_date` |
| `homework` | `ix_homework_id`, `ix_homework_class_id`, `ix_homework_teacher_user_id` |
| `exams` | `ix_exams_id` |
| `exam_schedules` | `ix_exam_schedules_id`, `ix_exam_schedules_exam_id`, `ix_exam_schedules_class_id`, `ix_exam_schedules_exam_date` |
| `student_results` | `ix_student_results_id`, `ix_student_results_student_id`, `ix_student_results_class_id`, `ix_student_results_exam_id` |
| `circulars` | `ix_circulars_id`, `ix_circulars_published_date`, `ix_circulars_audience`, `ix_circulars_class_id` |
| `school_events` | `ix_school_events_id`, `ix_school_events_event_type`, `ix_school_events_start_date`, `ix_school_events_audience`, `ix_school_events_class_id` |
| `student_fees` | `ix_student_fees_id`, `ix_student_fees_student_id`, `ix_student_fees_academic_year`, `ix_student_fees_due_date` |
| `download_forms` | `ix_download_forms_id`, `ix_download_forms_category`, `ix_download_forms_audience`, `ix_download_forms_class_id`, `ix_download_forms_published_date` |

The named composite uniques are `uq_teacher_class_subject`, `uq_parent_student`, `uq_student_attendance_date`, `uq_exam_class_subject_date`, and `uq_student_exam_subject`.

### Defaults: database versus ORM only

Database defaults are only `now()` for historical timestamp columns, plus `student_results.result_status = 'PRESENT'`. The following are **Python/ORM-side defaults only** and must not become MySQL `DEFAULT` clauses in the frozen bootstrap: `academic_year='2026-2027'` and `is_active=True` on `exams`/`school_classes`; `is_active=True` on `users`, `students`, `homework`, `circulars`, `download_forms`, `school_events`, and `student_fees`; circular category/audience `General`/`ALL`; download category/audience `GENERAL`/`ALL`; event type/audience `EVENT`/`ALL`; `teacher_classes.is_class_teacher=False`; `student_fees.fee_type='TUITION'` and `paid_amount=0`; and `student_results.result_status='PRESENT'` (also server-side).

### Later migration compatibility

The frozen baseline excludes every later object. `9c6c25f1cda7` creates only `notifications`; `c37b0e63a001` adds only `exams.results_published`; `e4a1b2c3d4e5` adds two `users` columns and two outbox tables; `f5b2c3d4e5f6` creates verification tokens; `a7b8c9d0e1f2` adds email-policy columns/table; and `c8d9e0f1a2b3` adds `users.auth_version` and reset tokens. No duplicate object is present in the reconstructed baseline, and both heads remain reachable once the handoff is valid.

## Audited handoff preconditions and implementation plan

1. The bootstrap command must connect only to an explicitly named disposable/new database and fail if any of the 17 baseline tables or `alembic_version` exists.
2. It must execute a reviewed frozen SQL artifact, then query `information_schema` to verify all tables, columns, nullability, FK actions, unique constraints, and named indexes above.
3. Only after that exact structural verification may it record revision `6f31cdd8d471`; an empty or partially initialized schema must fail before any stamp action.
4. It must invoke `alembic upgrade heads`, then verify both heads (`a7b8c9d0e1f2`, `c8d9e0f1a2b3`) and the email/reset tables.
5. Test scenarios: empty-database rejection/acceptance; baseline structural verification; upgrade to both heads; downgrade to the verified baseline state in a separate disposable database; re-upgrade; and MySQL queue concurrency/timezone tests.

### Decision

The baseline is **safe to turn into an executable bootstrap artifact only after the frozen SQL artifact itself undergoes review against this matrix**. The source evidence is complete for the historical ORM schema; no deployed migration revision needs to change. The remaining implementation risk is transcription of that reviewed DDL and the explicit, guarded baseline-revision handoff—not an unresolved historical-schema gap.
