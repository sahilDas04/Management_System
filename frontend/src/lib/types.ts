export type Role = 'ADMIN' | 'TEACHER' | 'STUDENT' | 'PARENT'
export type Status = 'PRESENT' | 'ABSENT' | 'LATE' | 'LEAVE'
export type Num = number | string

export type Site = { school_name: string; currency: string; timezone: string }
export type SectionRef = { id: number; classroom_id: number; label: string }
export type StudentRef = { id: number; name: string; admission_number: string; has_photo: boolean }
export type EnrollmentRef = {
  id: number
  roll_number: number
  section: SectionRef
  year: { id: number; name: string }
}
export type Account = {
  id: number
  username: string
  first_name: string
  last_name: string
  name: string
  email: string
  phone: string
  role: Role
  is_active: boolean
  last_login: string | null
}
export type Child = StudentRef & { enrollment: EnrollmentRef | null }
export type Me = Account & {
  must_change_password: boolean
  can_publish_notices: boolean
  teacher_id: number | null
  students: Child[]
}
export type Slip = { username: string; temporary_password: string | null }

export type Paged<T> = { items: T[]; total: number; page: number; size: number }

export type Year = {
  id: number
  name: string
  start_date: string
  end_date: string
  is_current: boolean
}
export type Subject = { id: number; name: string; code: string }
export type Options = {
  years: Year[]
  classrooms: { id: number; name: string; class_teacher_id: number | null; subject_ids: number[] }[]
  sections: (SectionRef & { name: string })[]
  subjects: Subject[]
  teachers: { id: number; name: string }[]
  teaching: { year_id: number; section_id: number; subject_id: number }[]
}

export type StudentRow = Child & {
  is_active: boolean
  guardian_name: string
  guardian_phone: string
}
export type StudentDetail = StudentRow & {
  account: Account
  date_of_birth: string | null
  address: string
  admission_date: string
  enrollments: EnrollmentRef[]
  parents: Account[]
}
export type Teacher = {
  id: number
  name: string
  employee_id: string
  qualification: string
  joining_date: string
  address: string
  can_publish_notices: boolean
  is_active: boolean
  has_photo: boolean
  account: Account
  assignments: {
    id: number
    subject: string
    section: SectionRef
    year: string
    is_current: boolean
  }[]
  class_teacher_of?: string[]
}

export type Summary = {
  present: number
  absent: number
  late: number
  leave: number
  total: number
  percentage: number | null
}
export type Leave = {
  id: number
  student: StudentRef
  section: SectionRef
  start_date: string
  end_date: string
  reason: string
  status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'CANCELLED'
  requested_by: string | null
  decided_by: string | null
  decision_note: string
  created_at: string
}

export type Exam = {
  id: number
  name: string
  year_id: number
  year: string
  start_date: string
  end_date: string
  is_published: boolean
}
export type Paper = {
  id: number
  section_id: number
  subject_id: number
  section: SectionRef
  subject: string
  max_marks: number
  pass_marks: number
  entered: number
  enrolled: number
  can_mark: boolean
}
export type Result = {
  enrollment: EnrollmentRef
  student: StudentRef
  subjects: {
    exam_subject_id: number
    subject: string
    marks: Num | null
    max_marks: number
    pass_marks: number
    status: 'Pass' | 'Fail' | 'Absent' | 'Not entered'
  }[]
  total: Num
  max_total: number
  percentage: Num
  grade: string
  grade_point: Num | null
  outcome: 'Pass' | 'Fail' | 'Incomplete'
  position?: number | null
}

export type Payment = {
  id: number
  amount: Num
  payment_date: string
  method: string
  reference: string
  receipt_number: string
  notes: string
  received_by: string | null
}
export type Fee = {
  id: number
  student: StudentRef
  section: SectionRef
  year: string
  fee_type: string
  amount_due: Num
  paid: Num
  balance: Num
  due_date: string
  status: 'PAID' | 'PARTIAL' | 'PENDING' | 'OVERDUE'
  payments?: Payment[]
}
export type Totals = { due: Num; paid: Num; balance: Num }

export type Submission = {
  id: number
  answer: string
  file: { name: string; size: number } | null
  submitted_at: string
  late: boolean
  marks: Num | null
  feedback: string
  reviewed_at: string | null
}
export type Homework = {
  id: number
  year_id: number
  section_id: number
  subject_id: number
  section: SectionRef
  subject: string
  title: string
  instructions: string
  due_date: string
  max_marks: number | null
  created_by: string | null
  submitted?: number
  to_review?: number
  submission?: Submission | null
}

export type Lesson = {
  id: number
  year_id: number
  section_id: number
  subject_id: number
  teacher_id: number
  day: string
  start_time: string
  end_time: string
  section: SectionRef
  subject: string
  teacher: string
}
export type Notice = {
  id: number
  title: string
  description: string
  publish_date: string
  expiry_date: string | null
  audience: 'ALL' | 'TEACHERS' | 'STUDENTS' | 'CLASS'
  classroom_id: number | null
  classroom: string | null
  is_published: boolean
  author: string | null
  can_edit: boolean
}
export type CalendarItem = {
  id: number
  title: string
  kind: 'HOLIDAY' | 'EVENT' | 'MEETING' | 'EXAM'
  start_date: string
  end_date: string
  description: string
}
export type Risk = {
  student: StudentRef
  section: SectionRef
  score: number
  level: 'high' | 'watch'
  reasons: { kind: string; text: string; weight: number }[]
}
export type Book = {
  id: number
  title: string
  author: string
  isbn: string
  shelf: string
  copies: number
  available: number
}
export type Loan = {
  id: number
  book: string
  student: StudentRef
  issued_on: string
  due_on: string
  returned_on: string | null
  overdue: boolean
}
