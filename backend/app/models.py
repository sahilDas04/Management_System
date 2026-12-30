"""Every table in one place, for Alembic and the scripts. Features import their own."""

from .features.academics.models import (
    AcademicYear,
    Classroom,
    Enrollment,
    Section,
    Subject,
    TeachingAssignment,
    classroom_subjects,
)
from .features.attendance.models import Attendance, AttendanceStatus, LeaveRequest, LeaveStatus
from .features.auth.models import AuthSession, LoginFailure, PasswordReset, Role, User
from .features.calendar.models import CalendarEvent, EventKind
from .features.conduct.models import BehaviourKind, BehaviourNote
from .features.exams.models import Exam, ExamSubject, GradeScale, Mark
from .features.fees.models import FeeStructure, FeeType, Payment, PaymentMethod, StudentFee
from .features.homework.models import Homework, HomeworkSubmission
from .features.library.models import Book, BookLoan
from .features.notices.models import Audience, Notice
from .features.people.models import Guardianship, Student, Teacher
from .features.timetable.models import Day, TimetableEntry
from .shared.models import AuditLog, StoredFile
