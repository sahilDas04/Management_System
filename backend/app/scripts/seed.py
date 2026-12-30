"""Sample school for development. Adds to a new database or a freshly imported one."""

import random
from datetime import date, time, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.clock import now, today
from ..features.auth.security import hash_password
from ..models import (
    AcademicYear,
    Attendance,
    AttendanceStatus,
    Audience,
    BehaviourKind,
    BehaviourNote,
    Book,
    BookLoan,
    CalendarEvent,
    Classroom,
    Day,
    Enrollment,
    EventKind,
    Exam,
    ExamSubject,
    FeeStructure,
    FeeType,
    Homework,
    HomeworkSubmission,
    LeaveRequest,
    Mark,
    Notice,
    Payment,
    PaymentMethod,
    Role,
    Section,
    Student,
    StudentFee,
    Subject,
    Teacher,
    TeachingAssignment,
    TimetableEntry,
    User,
)

FIRST = """Ananya Rohan Meera Kabir Ishita Dev Fatima Arjun Zoya Vihaan Nisha Omar Priya Samuel
Tara Yusuf Leela Nikhil Grace Aditya Sana Rahul Maria Kiran Diya Imran Pooja Joseph Neha Farhan
Riya Manav Asha Tenzin Kavya Daniel Simran Varun Ayesha Harsh""".split()
LAST = """Iyer Khan Das Menon Kapoor Fernandes Bose Reddy Sheikh Nair Joshi Thomas Gill Verma
Lama Pillai Mehta Siddiqui Rao Chowdhury""".split()
TEACHERS = [
    ("Rajiv", "Menon", "M.Sc. Physics"),
    ("Lakshmi", "Rao", "M.A. English"),
    ("Thomas", "Fernandes", "M.A. History"),
    ("Nasreen", "Sheikh", "M.Tech. Computer Science"),
    ("Gurpreet", "Gill", "M.Sc. Mathematics"),
]
SUBJECTS = [
    ("Mathematics", "MATH"), ("Science", "SCI"), ("English", "ENG"), ("History", "HIST"),
    ("Computer Science", "CS"),
]  # fmt: skip
BOOKS = [
    ("The Jungle Book", "Rudyard Kipling", "F-12", 4),
    ("Wings of Fire", "A. P. J. Abdul Kalam", "B-03", 3),
    ("A Brief History of Time", "Stephen Hawking", "S-21", 2),
    ("Malgudi Days", "R. K. Narayan", "F-07", 5),
    ("The Diary of a Young Girl", "Anne Frank", "B-11", 2),
    ("Sapiens", "Yuval Noah Harari", "H-02", 1),
    ("Alice's Adventures in Wonderland", "Lewis Carroll", "F-01", 3),
    ("The Story of My Experiments with Truth", "M. K. Gandhi", "B-05", 2),
]
SLOTS = [("09:00", "09:45"), ("09:45", "10:30"), ("10:50", "11:35"), ("11:35", "12:20")]


def seed_demo(db: Session) -> str:
    if db.scalar(select(func.count()).select_from(Student)) > 1:
        return "This database already has students, so nothing was added."
    db.info["no_audit"] = True
    rng = random.Random(7)
    day0 = today()
    shared_hash: dict[str, str] = {}

    def person(username, first, last, role, password):
        existing = db.scalar(select(User).where(User.username == username))
        if existing:
            return existing
        if password not in shared_hash:
            shared_hash[password] = hash_password(password)
        user = User(
            username=username, first_name=first, last_name=last, role=role,
            email=f"{username}@school.example", phone=f"555-0{rng.randint(100, 199)}",
            password_hash=shared_hash[password],
        )  # fmt: skip
        db.add(user)
        db.flush()
        return user

    admin = person("admin", "System", "Admin", Role.ADMIN, "admin12345")
    maya = person("teacher1", "Maya", "Sharma", Role.TEACHER, "teacher12345")
    aarav = person("student1", "Aarav", "Khan", Role.STUDENT, "student12345")
    maya.can_publish_notices = True

    year = db.scalar(select(AcademicYear).where(AcademicYear.is_current))
    if not year:
        year = AcademicYear(
            name=str(day0.year), start_date=date(day0.year, 1, 1),
            end_date=date(day0.year, 12, 31), is_current=True,
        )  # fmt: skip
        db.add(year)

    subjects = []
    for name, code in SUBJECTS:
        subject = db.scalar(select(Subject).where(Subject.code == code))
        if not subject:
            subject = Subject(name=name, code=code)
            db.add(subject)
        subjects.append(subject)

    teachers = [maya.teacher or Teacher(user=maya, employee_id="EMP-001", joining_date=day0)]
    db.add(teachers[0])
    teachers[0].qualification = teachers[0].qualification or "M.Sc. Mathematics"
    for number, (first, last, qualification) in enumerate(TEACHERS, start=2):
        user = person(f"teacher{number}", first, last, Role.TEACHER, "teacher12345")
        teachers.append(
            Teacher(
                user=user, employee_id=f"EMP-{number:03}", qualification=qualification,
                joining_date=date(2018 + number, 6, 1),
            )
        )  # fmt: skip
    db.add_all(teachers)
    db.flush()

    sections = []
    for index, grade in enumerate(("Grade 8", "Grade 9", "Grade 10")):
        classroom = db.scalar(select(Classroom).where(Classroom.name == grade))
        if not classroom:
            classroom = Classroom(name=grade)
            db.add(classroom)
        classroom.class_teacher_id = teachers[{0: 2, 1: 1, 2: 0}[index]].id
        classroom.subjects = subjects
        db.flush()
        for letter in ("A", "B"):
            section = db.scalar(
                select(Section).where(Section.classroom_id == classroom.id, Section.name == letter)
            )
            if not section:
                section = Section(classroom=classroom, name=letter)
                db.add(section)
            sections.append(section)
    db.flush()

    # Who teaches what: subject index -> teacher index, alternating maths between two people.
    def teacher_for(section_index: int, subject_index: int) -> Teacher:
        if subject_index == 0:
            return teachers[0] if section_index >= 3 else teachers[5]
        return teachers[subject_index]

    for si, section in enumerate(sections):
        for ji, subject in enumerate(subjects):
            key = dict(
                teacher_id=teacher_for(si, ji).id, year_id=year.id, section_id=section.id,
                subject_id=subject.id,
            )  # fmt: skip
            if not db.scalar(select(TeachingAssignment).filter_by(**key)):
                db.add(TeachingAssignment(**key))
    for di, day in enumerate(list(Day)[:5]):
        for pi, (start, end) in enumerate(SLOTS):
            used = set()
            for si, section in enumerate(sections):
                for offset in range(len(subjects)):
                    ji = (si + pi + di + offset) % len(subjects)
                    teacher = teacher_for(si, ji)
                    if teacher.id not in used:
                        used.add(teacher.id)
                        db.add(
                            TimetableEntry(
                                year_id=year.id, section_id=section.id,
                                subject_id=subjects[ji].id, teacher_id=teacher.id, day=day,
                                start_time=time.fromisoformat(start),
                                end_time=time.fromisoformat(end),
                            )
                        )  # fmt: skip
                        break

    aarav_student = aarav.student or Student(
        user=aarav, admission_number="ADM-2026-001", admission_date=year.start_date,
        guardian_name="Imran Khan", guardian_phone="555-0199",
    )  # fmt: skip
    db.add(aarav_student)
    db.flush()
    names = [(f, rng.choice(LAST)) for f in FIRST]
    enrollments: dict[int, list[Enrollment]] = {s.id: [] for s in sections}
    home = sections[4]
    existing = db.scalar(select(Enrollment).where(Enrollment.student_id == aarav_student.id))
    if not existing:
        existing = Enrollment(
            student_id=aarav_student.id, year_id=year.id, section_id=home.id, roll_number=1
        )
        db.add(existing)
    enrollments[existing.section_id].append(existing)
    for number in range(2, 73):
        first, last = names[number % len(names)]
        if number >= len(names):
            last = rng.choice(LAST)
        user = person(f"student{number}", first, last, Role.STUDENT, "student12345")
        section = sections[number % len(sections)]
        student = Student(
            user=user, admission_number=f"ADM-2026-{number:03}", admission_date=year.start_date,
            date_of_birth=date(2010 + rng.randint(0, 3), rng.randint(1, 12), rng.randint(1, 28)),
            guardian_name=f"{rng.choice(FIRST)} {last}", guardian_phone=f"555-0{100 + number}",
            address=f"{rng.randint(1, 90)} {rng.choice(['Lake', 'School', 'Station'])} Road",
        )  # fmt: skip
        db.add(student)
        db.flush()
        enrollment = Enrollment(
            student_id=student.id, year_id=year.id, section_id=section.id,
            roll_number=len(enrollments[section.id]) + 1,
        )  # fmt: skip
        db.add(enrollment)
        enrollments[section.id].append(enrollment)
    parent = person("parent1", "Imran", "Khan", Role.PARENT, "parent12345")
    sibling = db.get(Student, enrollments[sections[0].id][0].student_id)
    sibling.user.first_name, sibling.user.last_name = "Zara", "Khan"
    sibling.guardian_name = "Imran Khan"
    parent.children = [aarav_student, sibling]
    db.flush()

    # How each student tends to do, so the numbers hang together.
    everyone = [e for group in enrollments.values() for e in group]
    ability = {e.id: min(max(rng.gauss(68, 14), 28), 97) for e in everyone}
    presence = {e.id: 0.94 if ability[e.id] > 48 else 0.66 for e in everyone}
    ability[existing.id], presence[existing.id] = 81, 0.93

    marked = set(db.execute(select(Attendance.enrollment_id, Attendance.date)).tuples().all())
    days = [day0 - timedelta(days=d) for d in range(0, 60)]
    for day in days:
        if day.weekday() > 4 or day < year.start_date:
            continue
        for si, section in enumerate(sections):
            if day == day0 and si in (1, 5):
                continue  # these two have not taken the register yet
            for e in enrollments[section.id]:
                if (e.id, day) in marked:
                    continue
                roll = rng.random()
                if roll < presence[e.id]:
                    status = AttendanceStatus.LATE if rng.random() < 0.05 else "PRESENT"
                else:
                    status = AttendanceStatus.LEAVE if rng.random() < 0.2 else "ABSENT"
                db.add(
                    Attendance(
                        enrollment_id=e.id, date=day, status=AttendanceStatus(status),
                        marked_by_id=maya.id,
                    )
                )  # fmt: skip

    for title, offset, published in (
        ("Mid-term examination", 75, True),
        ("Final examination", 14, True),
    ):
        exam = Exam(
            name=title, year_id=year.id, start_date=day0 - timedelta(days=offset + 5),
            end_date=day0 - timedelta(days=offset), is_published=published,
        )  # fmt: skip
        db.add(exam)
        db.flush()
        for section in sections:
            for subject in subjects:
                paper = ExamSubject(
                    exam_id=exam.id, section_id=section.id, subject_id=subject.id,
                    max_marks=100, pass_marks=40,
                )  # fmt: skip
                db.add(paper)
                db.flush()
                for e in enrollments[section.id]:
                    score = min(max(round(rng.gauss(ability[e.id], 8)), 8), 100)
                    db.add(
                        Mark(
                            exam_subject_id=paper.id, enrollment_id=e.id,
                            marks_obtained=Decimal(score),
                        )
                    )  # fmt: skip

    for name, amount, offset in (
        ("Tuition", 12000, 45), ("Laboratory", 1500, 20), ("Transport", 3000, -15),
    ):  # fmt: skip
        fee_type = FeeType(name=name, description="")
        db.add(fee_type)
        db.flush()
        for classroom_id in {s.classroom_id for s in sections}:
            structure = FeeStructure(
                fee_type_id=fee_type.id, year_id=year.id, classroom_id=classroom_id,
                amount=Decimal(amount), due_date=day0 - timedelta(days=offset),
            )  # fmt: skip
            db.add(structure)
            db.flush()
            for section in sections:
                if section.classroom_id != classroom_id:
                    continue
                for e in enrollments[section.id]:
                    fee = StudentFee(
                        enrollment_id=e.id, fee_structure_id=structure.id,
                        amount_due=structure.amount, due_date=structure.due_date,
                    )  # fmt: skip
                    db.add(fee)
                    db.flush()
                    share = rng.choices((1, 0.5, 0), (75, 12, 13) if offset > 0 else (30, 5, 65))[0]
                    if share:
                        paid_on = day0 - timedelta(days=rng.randint(0, 150))
                        db.add(
                            Payment(
                                student_fee_id=fee.id, amount=structure.amount * Decimal(share),
                                payment_date=paid_on, method=rng.choice(list(PaymentMethod)[:4]),
                                receipt_number=f"RCPT-{rng.getrandbits(48):012X}",
                                received_by_id=admin.id,
                            )
                        )  # fmt: skip

    db.add_all(
        [
            Notice(
                title="Winter break and reopening",
                description="School closes for the winter break and reopens on the first Monday "
                "of the new term. Library books on loan can be returned after the break.",
                publish_date=day0 - timedelta(days=3), audience=Audience.ALL, is_published=True,
                author_id=admin.id,
            ),
            Notice(
                title="Parent-teacher meeting for Grade 10",
                description="Report cards will be discussed one to one. Please bring any "
                "questions about subject choices.",
                publish_date=day0 - timedelta(days=1), audience=Audience.CLASS,
                classroom_id=home.classroom_id, is_published=True, author_id=maya.id,
            ),
            Notice(
                title="Final marks are due on Friday",
                description="Please enter all outstanding marks so report cards can be printed.",
                publish_date=day0 - timedelta(days=5), audience=Audience.TEACHERS,
                is_published=True, author_id=admin.id,
            ),
            CalendarEvent(
                title="New Year holiday", kind=EventKind.HOLIDAY,
                start_date=date(day0.year + 1, 1, 1), end_date=date(day0.year + 1, 1, 1),
            ),
            CalendarEvent(
                title="Parent-teacher meeting", kind=EventKind.MEETING,
                start_date=day0 + timedelta(days=10), end_date=day0 + timedelta(days=10),
            ),
            CalendarEvent(
                title="Science fair", kind=EventKind.EVENT,
                start_date=day0 + timedelta(days=21), end_date=day0 + timedelta(days=22),
                description="Projects are set up in the main hall from 8:30.",
            ),
        ]
    )  # fmt: skip

    tasks = [
        ("Quadratic equations, exercise 4.2", "Questions 1 to 12. Show your working.", 0, -6, 20),
        ("Reading log, chapters 3 and 4", "Summarise each chapter in five sentences.", 2, -3, None),
        ("Trigonometry worksheet", "Complete both sides of the worksheet.", 0, 3, 25),
        ("Lab report: refraction", "Use the template from class. Attach it as a PDF.", 1, 6, 30),
    ]
    for title, instructions, ji, offset, marks in tasks:
        for si in (4, 5):
            homework = Homework(
                year_id=year.id, section_id=sections[si].id, subject_id=subjects[ji].id,
                title=title, instructions=instructions, due_date=day0 + timedelta(days=offset),
                max_marks=marks, created_by_id=teacher_for(si, ji).user_id,
            )  # fmt: skip
            db.add(homework)
            db.flush()
            for e in enrollments[sections[si].id]:
                chance = ability[e.id] / 100 if offset < 0 else 0.25
                if rng.random() > chance or (e is existing and offset > 0):
                    continue
                reviewed = offset < -4 and rng.random() < 0.6
                db.add(
                    HomeworkSubmission(
                        homework_id=homework.id, enrollment_id=e.id,
                        answer="Finished in my notebook, working shown for each question.",
                        submitted_at=now() - timedelta(days=max(-offset, 0) + 1),
                        marks=Decimal(round(marks * ability[e.id] / 100))
                        if reviewed and marks
                        else None,
                        feedback="Clear working." if reviewed else "",
                        reviewed_at=now() if reviewed else None,
                    )
                )  # fmt: skip

    struggling = sorted(everyone, key=lambda e: ability[e.id])[:4]
    for e in struggling:
        for back, note in ((12, "Homework not brought to class."), (4, "Disrupted the lesson.")):
            db.add(
                BehaviourNote(
                    student_id=e.student_id, kind=BehaviourKind.CONCERN, note=note,
                    date=day0 - timedelta(days=back), author_id=maya.id,
                )
            )  # fmt: skip
    db.add(
        BehaviourNote(
            student_id=aarav_student.id, kind=BehaviourKind.MERIT,
            note="Helped a classmate catch up after an absence.",
            date=day0 - timedelta(days=9), author_id=maya.id,
        )
    )  # fmt: skip
    for e, reason, start in (
        (existing, "Family wedding out of town", 7),
        (enrollments[home.id][3], "Dental surgery", 3),
    ):
        db.add(
            LeaveRequest(
                enrollment_id=e.id, start_date=day0 + timedelta(days=start),
                end_date=day0 + timedelta(days=start + 1), reason=reason,
                requested_by_id=parent.id if e is existing else None,
            )
        )  # fmt: skip

    books = [Book(title=t, author=a, shelf=s, copies=c) for t, a, s, c in BOOKS]
    db.add_all(books)
    db.flush()
    for number, book in enumerate(books[:5]):
        borrower = existing if number == 0 else everyone[number * 7]
        issued = day0 - timedelta(days=5 + number * 4)
        db.add(
            BookLoan(
                book_id=book.id, student_id=borrower.student_id, issued_on=issued,
                due_on=issued + timedelta(days=14),
            )
        )  # fmt: skip
    db.commit()
    db.info.pop("no_audit", None)
    return f"Added a sample school with {len(everyone)} students and {len(teachers)} teachers."
