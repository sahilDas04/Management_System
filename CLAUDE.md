# CLAUDE.md

## Project

Django-based Student Management System at the repository root. The app provides role-based management of students, teachers, academics, attendance, examinations, fees, notices, and timetables.

Stack: Python 3.14, Django 6.1, SQLite (development), Django templates, Tailwind CSS 4, minimal vanilla JavaScript.

## Commands

Use the project virtual environment:

```powershell
.\.venv\Scripts\python.exe manage.py runserver
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Tailwind:

```powershell
npm run css:build
npm run css:watch
```

Rebuild `static/css/tailwind.css` after changing templates or `assets/css/input.css`.

Demo local accounts (if seeded): `admin/admin12345`, `teacher1/teacher12345`, `student1/student12345`.

## Architecture

Django apps by responsibility:

- `accounts`: custom `User`, roles, login/logout, password change/reset, self-profile editing, decorators, context processors.
- `students`: `StudentProfile`, student CRUD, search/filter/pagination, CSV export, self-profile.
- `teachers`: `TeacherProfile`, teacher CRUD, self-profile, assignments.
- `academics`: academic years, classes, sections, subjects, enrollments, teaching assignments.
- `attendance`: daily attendance, monthly register, per-student history, CSV export.
- `examinations`: exams, exam subjects, marks, grading, results, report cards, CSV export.
- `fees`: fee types, fee structures, student fee assignments, payments, receipts, CSV export.
- `notices`: targeted notices, publishing/archiving, teacher publishing permission.
- `timetable`: weekly timetable entries with overlap validation.
- `dashboard`: role-specific dashboards and live summary figures.

Role checks are enforced in views with `accounts/decorators.py` (`admin_required`, `role_required`) and queryset scoping. Do not rely on template-only hiding for authorization. Custom user roles are `ADMIN`, `TEACHER`, and `STUDENT`.

## Key Business Rules

- `AUTH_USER_MODEL = "accounts.User"`.
- One current academic year is enforced in `AcademicYear.save()`.
- Enrollment roll numbers are unique per academic year, class, and section.
- Attendance is unique per enrollment and date. Percentage uses `(present + late) / total`; leave remains in the denominator.
- Exam marks are unique per exam subject and enrollment. Missing or absent marks make a result incomplete; pass/fail requires all marks and subject pass thresholds.
- Grades use `GradeScale` records when configured, otherwise the default scale in `examinations/models.py` (`A+` through `F`).
- Student fee assignments are unique per enrollment and fee structure. Payments may be partial but cannot exceed the outstanding balance through the payment form.
- Fee status is derived: paid, partial, pending, or overdue.
- Teachers can create/manage notices only when `User.can_publish_notices` is true, and only their own notices unless admin.
- Timetable entries reject overlapping time slots for the same class/section or the same teacher.
- Protected academic and financial records should be deactivated or retained rather than deleted.

## UI Conventions

- Extend `templates/base.html`; use the shared component classes in `assets/css/input.css` (`card`, `btn-*`, `form-input`, `data-table`, `badge-*`, `alert-*`, etc.).
- Reuse `templates/partials/form_fields.html`, `messages.html`, and `pagination.html`.
- Forms use server-side validation and Tailwind widget classes.
- Destructive actions require confirmation/posting; state-changing requests use CSRF.
- Report card and fee receipt pages are print-friendly and can be saved as PDF using the browser print dialog.

## Testing

Run the full suite before finishing changes:

```powershell
.\.venv\Scripts\python.exe manage.py test
```

Tests cover authentication/role boundaries, CRUD flows, attendance, exam marks/results, fee assignment/payments, notices, timetable overlap, and exports. Add tests for new workflows and unauthorized access.

After structural changes also run:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check
```

## Environment and Security

- Configuration is read from environment variables where available, including `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, and `DJANGO_ALLOWED_HOSTS`.
- Never commit `db.sqlite3`, uploaded media, `.venv`, or secrets.
- Do not store payment card details or sensitive credentials.
- Avoid permanent deletion of referenced academic or financial history.

## Known Limitations

- PDF output is implemented through print-friendly HTML pages and the browser print/save-as-PDF workflow, not a server-side PDF library.
- Online payment gateways are intentionally out of scope.
- Attendance lock periods and advanced audit logging are not implemented.
- Student gender is not stored because the initial data model does not require it.
