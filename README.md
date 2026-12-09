# Student Management System

A simple, modular **Student Management System** built with **Python, Django, HTML, and Tailwind CSS**. The application is designed to help an educational institution manage students, teachers, classes, subjects, attendance, examinations, fees, notices, and timetables from one place.

> **Project status:** MVP implemented. The current codebase includes project setup, a custom user model with roles, authentication, student and teacher management, academic years, classes, sections, subjects, enrollment, teaching assignments, role-based dashboards, attendance, examinations and marks, fees and payments, notices, timetables, CSV exports, and print-friendly report cards and receipts.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Objectives](#objectives)
- [User Roles](#user-roles)
- [Main Features](#main-features)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Database Design](#database-design)
- [Getting Started](#getting-started)
- [Tailwind CSS Setup](#tailwind-css-setup)
- [Running the Application](#running-the-application)
- [Development Roadmap](#development-roadmap)
- [Security and Validation](#security-and-validation)
- [Future Enhancements](#future-enhancements)
- [Contributing](#contributing)
- [Useful Documentation](#useful-documentation)
- [License](#license)

---

## Project Overview

The Student Management System provides role-based access for administrators, teachers, and students. Each role gets access to the information and actions relevant to it.

The project follows a traditional Django architecture:

- **Django** handles server-side logic, routing, authentication, permissions, database operations, and HTML rendering.
- **Django Templates** render the user interface.
- **Tailwind CSS** provides responsive styling.
- **Vanilla JavaScript** is used only for small interactive elements where needed.
- **SQLite** is suitable for initial local development; **PostgreSQL** is planned for production deployment.

The aim is to keep the application easy to understand, maintain, and extend without introducing unnecessary complexity.

## Objectives

- Maintain student and teacher records in one system.
- Organize academic years, classes, sections, and subjects.
- Record and review daily student attendance.
- Manage examinations, marks, grades, and report cards.
- Track fee structures, payments, and outstanding balances.
- Share notices and publish class timetables.
- Provide different dashboards and permissions for each user role.

## User Roles

| Role | Main responsibilities |
|---|---|
| **Admin** | Manage users, students, teachers, academic settings, attendance, examinations, fees, notices, and timetables. View institution-wide reports. |
| **Teacher** | View assigned classes and subjects, mark attendance, enter marks for assigned subjects, and view relevant notices and timetables. |
| **Student** | View their own profile, attendance, examination results, fee status, notices, and class timetable. |

Access is enforced on the server with Django permissions and view-level checks. Hiding a navigation link in a template is not treated as authorization.

## Main Features

### 1. Authentication and User Management

- Login and logout.
- Admin-controlled user creation.
- Role-based access for Admin, Teacher, and Student.
- Password change.
- Profile management through student and teacher profiles.
- Activate or deactivate user accounts.

### 2. Admin Dashboard

- Total number of students, teachers, classes, and subjects.
- Recent student registrations.
- Recent enrollments.
- Quick links to common management actions.
- Teacher and student dashboards tailored to their own records.

> Attendance and fee summaries, notices, and charts will be added with those modules.

### 3. Student Management

- Add, view, update, and deactivate student records.
- Search by student name, admission number, username, or email.
- Filter students by status, academic year, and class.
- Student profile with contact and guardian information.
- Upload and display a student photograph.
- View enrollment history.

Suggested student information:

| Field | Description |
|---|---|
| Admission / Student ID | Unique student identifier |
| Full name | Student's name |
| Email and phone | Contact information |
| Date of birth | Student's date of birth |
| Address | Residential address |
| Guardian details | Guardian name and contact number |
| Roll number | Roll number within the relevant class/session |
| Class and section | Current academic placement |
| Admission date | Date of admission |

### 4. Teacher Management

- Add, view, update, and deactivate teacher records.
- Teacher profile and contact information.
- Assign teachers to classes and subjects.
- View a teacher's assigned classes and subjects.

### 5. Academic Management

- Create and manage academic years or sessions.
- Create classes and sections.
- Add subjects.
- Assign subjects to classes.
- Assign teachers to subjects/classes.
- Enroll students in a class for an academic year.
- Enforce one current academic year, unique roll numbers, and one enrollment per student per year.

### 6. Attendance Management

Planned: select an academic year, class, section, and date; mark students as Present, Absent, Late, or On Leave; view reports and percentages.

### 7. Examination and Results Management

Planned: create examinations, define exam subjects and maximum marks, enter marks, calculate totals and grades, and generate report cards.

### 8. Fees Management

Planned: class-wise fee structures, assigned fees, manual payment records, balances, receipts, and outstanding reports.

> Online payment gateway integration is intentionally outside the initial project scope.

### 9. Notice Board

Planned: create, publish, and archive notices with audience targeting.

### 10. Timetable Management

Planned: class and section timetables with subjects, teachers, days, and time slots.

### 11. Reports and Dashboard Utilities

- Search, filter, and paginate records.
- CSV and PDF exports are planned.
- Dashboard charts are planned.

## Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Backend | Python, Django | Application logic and server-side rendering |
| Frontend | HTML5, Django Templates | Page structure and dynamic content |
| Styling | Tailwind CSS | Responsive UI and reusable utility styles |
| Client-side interaction | Vanilla JavaScript | Small UI interactions |
| Database (development) | SQLite | Local development |
| Database (production target) | PostgreSQL | Production database |
| Charts | Chart.js (planned) | Dashboard visualizations |
| Version control | Git and GitHub | Source control |

## Project Structure

```text
student-management-system/
│
├── manage.py
├── requirements.txt
├── package.json
├── README.md
│
├── config/                     # Django project configuration
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── dashboard/                  # Role-based dashboards
├── accounts/                   # Custom user model, login, roles, profiles
├── students/                   # Student records and student profiles
├── teachers/                   # Teacher records and assignments
├── academics/                  # Academic years, classes, sections, subjects
├── attendance/                 # Scaffolded for daily attendance
├── examinations/               # Scaffolded for exams, marks, report cards
├── fees/                       # Scaffolded for fees and payments
├── notices/                    # Scaffolded for notices
├── timetable/                  # Scaffolded for schedules
│
├── templates/
│   ├── base.html
│   ├── partials/
│   ├── accounts/
│   ├── dashboard/
│   ├── students/
│   ├── teachers/
│   └── academics/
│
├── assets/
│   └── css/
│       └── input.css           # Tailwind source stylesheet
│
├── static/
│   ├── css/
│   │   └── tailwind.css        # Generated CSS (build output)
│   ├── js/
│   └── images/
│
└── media/                      # Uploaded files (development only)
    └── student_photos/
```

Each Django app contains `models.py`, `views.py`, `urls.py`, `forms.py`, `admin.py`, and `tests.py` where relevant.

## Database Design

| Django app | Models | Purpose |
|---|---|---|
| `accounts` | `User` | Authentication and role (`ADMIN`, `TEACHER`, `STUDENT`) |
| `students` | `StudentProfile` | Student personal, guardian, photo, and admission details |
| `teachers` | `TeacherProfile` | Teacher employee, qualification, and contact details |
| `academics` | `AcademicYear`, `ClassRoom`, `Section`, `Subject`, `Enrollment`, `TeachingAssignment` | Academic structure and assignments |
| `attendance` | planned `Attendance` | Student attendance by date and class/session |
| `examinations` | planned `Exam`, `ExamSubject`, `Mark` | Examination setup and student results |
| `fees` | planned `FeeStructure`, `StudentFee`, `Payment` | Fees due and payment records |
| `notices` | planned `Notice` | Announcements and audiences |
| `timetable` | planned `TimetableEntry` | Subject, teacher, room, day, and time-slot details |

### Important relationships and constraints

- A user account can be associated with one student profile or one teacher profile.
- A student is enrolled in a class and section for a specific academic year.
- A class can have multiple subjects and sections.
- A teacher can have multiple teaching assignments.
- Duplicate roll numbers within the same academic year, class, and section are prevented.
- Duplicate enrollments for the same student and academic year are prevented.
- Duplicate teaching assignments are prevented.
- Foreign keys use `PROTECT` where deleting a parent would otherwise silently destroy academic history.

**Important:** The custom user model is configured in `accounts` and `AUTH_USER_MODEL = "accounts.User"` is set before migrations. Keep this configuration in place.

## Getting Started

### Prerequisites

- Python 3.12+ (the project currently runs on Python 3.14 with Django 6.1).
- pip.
- Node.js and npm (for compiling Tailwind CSS).
- Git.
- A code editor such as Visual Studio Code.

### 1. Clone the repository

```bash
git clone <your-repository-url>
cd student-management-system
```

### 2. Create and activate a virtual environment

**Windows PowerShell:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Python dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

`requirements.txt` contains Django and Pillow for image uploads.

### 4. Configure Django

The project and apps are already scaffolded. If starting from scratch, the custom user model must be defined before the first migration, and `AUTH_USER_MODEL` must be configured first:

```python
AUTH_USER_MODEL = "accounts.User"
```

### 5. Configure the database and migrations

SQLite is used for local development:

```bash
python manage.py makemigrations
python manage.py migrate
```

### 6. Create an administrator account

```bash
python manage.py createsuperuser
```

The account can access both the Django admin at `/admin/` and the application.

For local development you can also create demo data manually through the dashboard: add an academic year, subjects, classes, sections, a teacher, a student, enrollments, and teaching assignments.

## Tailwind CSS Setup

This project uses the Tailwind CSS CLI to compile utility classes into a static CSS file that Django serves.

### 1. Initialize npm (if `package.json` does not exist)

```bash
npm init -y
```

### 2. Install Tailwind CSS

```bash
npm install -D tailwindcss @tailwindcss/cli
```

### 3. Input stylesheet

`assets/css/input.css` scans Django templates and app Python files and defines the reusable component classes:

```css
@import "tailwindcss";

@source "../../templates";
@source "../../accounts";
@source "../../students";
@source "../../teachers";
@source "../../academics";
@source "../../dashboard";
@source "../../config";
```

### 4. Tailwind scripts in `package.json`

```json
{
  "scripts": {
    "css:watch": "tailwindcss -i ./assets/css/input.css -o ./static/css/tailwind.css --watch",
    "css:build": "tailwindcss -i ./assets/css/input.css -o ./static/css/tailwind.css --minify"
  }
}
```

### 5. Load the generated stylesheet in Django templates

In the `<head>` section of `templates/base.html`:

```html
{% load static %}
<link rel="stylesheet" href="{% static 'css/tailwind.css' %}">
```

`django.contrib.staticfiles` is enabled and `STATIC_URL` is configured in Django settings.

## Running the Application

Open **two terminal windows** from the project root.

**Terminal 1 — Start the Tailwind watcher:**

```bash
npm run css:watch
```

**Terminal 2 — Start Django:**

```bash
python manage.py runserver
```

Open the development server in your browser:

```text
http://127.0.0.1:8000/
```

To produce a one-off optimized stylesheet instead:

```bash
npm run css:build
```

The Django development server is for local development only.

## Development Roadmap

| Phase | Work | Status |
|---|---|---|
| 1 | Project setup, Django apps, Tailwind, base layout | Done |
| 2 | Custom user model, authentication, and roles | Done |
| 3 | Student and teacher management | Done |
| 4 | Academic years, classes, sections, subjects, enrollment, assignments | Done |
| 5 | Attendance management | Planned |
| 6 | Examinations and marks | Planned |
| 7 | Fees and notices | Planned |
| 8 | Timetable, dashboard charts, exports, and testing | Planned |
| 9 | Production settings and deployment | Planned |

### Initial MVP (Minimum Viable Product)

The first usable version includes:

- Admin login and role-based access.
- Student CRUD operations with search, filtering, and deactivation.
- Teacher CRUD operations with search, filtering, and deactivation.
- Class, section, and subject management.
- Student enrollment into a class and section.
- Teaching assignments.
- Role-based dashboards for administrators, teachers, and students.

## Security and Validation

- Django's authentication and password-hashing system is used.
- Role permissions are enforced in views and queries, not only in the UI.
- Django forms handle server-side validation.
- CSRF protection remains enabled for data-changing forms.
- Secret keys and production settings are read from environment variables with development fallbacks.
- Uploaded photos are limited to 2 MB and JPG, PNG, or WebP content types.
- Students can only view their own profile; teachers can only view their own profile.
- Database constraints prevent duplicate enrollment, roll numbers, sections, and teaching assignments.
- `DEBUG = False` enables HTTPS redirects, secure cookies, and HSTS.

Never commit secret keys, passwords, or production credentials to Git. `db.sqlite3`, media uploads, `.venv`, and `node_modules` are ignored by `.gitignore`.

## Future Enhancements

- Parent/guardian portal.
- Email notifications for notices, attendance, and fee reminders.
- Online payment gateway integration.
- Bulk student import using CSV or Excel.
- More detailed analytics and downloadable reports.
- Library management.
- Transport management.
- Optional mobile-friendly Progressive Web App (PWA).

## Contributing

1. Fork the repository.
2. Create a feature branch: `git checkout -b feature/your-feature-name`.
3. Make focused changes and add tests where appropriate.
4. Run `python manage.py test` before submitting changes.
5. Open a pull request with a clear description of the changes.

## Useful Documentation

- [Django documentation](https://docs.djangoproject.com/)
- [Django authentication and custom user models](https://docs.djangoproject.com/en/6.0/topics/auth/customizing/)
- [Tailwind CSS CLI installation](https://tailwindcss.com/docs/installation/tailwind-cli)
- [Chart.js documentation](https://www.chartjs.org/docs/latest/)

## License

No license has been selected yet. Add a `LICENSE` file and update this section before distributing the project publicly.
