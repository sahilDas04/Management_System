"""The short form in which people and classes appear inside other records."""

from ..features.academics.models import Enrollment, Section
from ..features.people.models import Student


def section_ref(section: Section) -> dict:
    return {"id": section.id, "classroom_id": section.classroom_id, "label": section.label}


def student_ref(student: Student) -> dict:
    return {
        "id": student.id,
        "name": student.user.full_name,
        "admission_number": student.admission_number,
        "has_photo": student.photo_id is not None,
    }


def enrollment_ref(enrollment: Enrollment) -> dict:
    return {
        "id": enrollment.id,
        "roll_number": enrollment.roll_number,
        "section": section_ref(enrollment.section),
        "year": {"id": enrollment.year_id, "name": enrollment.year.name},
    }
