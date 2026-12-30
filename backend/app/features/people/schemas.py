from pydantic import Field

from ...core.schemas import Email, Input, Name, Phone, SaneDate, Username


class ActiveIn(Input):
    is_active: bool


class AdminUserIn(Input):
    username: Username
    first_name: Name
    last_name: str = Field("", max_length=150)
    email: Email = ""
    phone: Phone = ""


class PersonIn(AdminUserIn):
    # Blank on create means "generate one"; blank on edit means "keep it".
    password: str = Field("", max_length=200)
    address: str = Field("", max_length=1000)


class StudentIn(PersonIn):
    admission_number: str = Field(min_length=1, max_length=30)
    admission_date: SaneDate
    date_of_birth: SaneDate | None = None
    guardian_name: str = Field("", max_length=150)
    guardian_phone: Phone = ""


class TeacherIn(PersonIn):
    employee_id: str = Field(min_length=1, max_length=30)
    joining_date: SaneDate
    qualification: str = Field("", max_length=150)
    can_publish_notices: bool = False


class ContactIn(Input):
    email: Email = ""
    phone: Phone = ""
    address: str = Field("", max_length=1000)
    date_of_birth: SaneDate | None = None
    guardian_name: str = Field("", max_length=150)
    guardian_phone: Phone = ""
