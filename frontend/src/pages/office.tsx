import { useState } from 'react'
import { ArrowRightIcon, PlusIcon } from 'lucide-react'
import { Confirm, FormDialog, Pick, SearchBox, choices, type Field, type Values } from '@/components/app/form'
import { DataTable, Empty, Loaded, PageHead, Pager, StudentLink, Tag, useFilters } from '@/components/app/page'
import { PasswordForm } from '@/pages/auth'
import { PhotoEditor } from '@/pages/people'
import { Section } from '@/components/app/page'
import { RecordForm } from '@/components/app/form'
import { Records } from '@/components/app/records'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { send, useGet, useOptions, useSend, useUser } from '@/lib/api'
import { addDays, fmtDate, fmtMoment, plural, sentence, useToday } from '@/lib/format'
import type { Book, Loan, Num, Paged, SectionRef, StudentRef, Subject, Teacher, Year } from '@/lib/types'

// ------------------------------------------------------------------ library

const BOOK: Field[] = [
  { name: 'title', label: 'Title', max: 200 }, { name: 'author', label: 'Author', half: true, optional: true, max: 200 },
  { name: 'isbn', label: 'ISBN', half: true, optional: true, max: 20 }, { name: 'shelf', label: 'Shelf', half: true, optional: true, max: 50 },
  { name: 'copies', label: 'Copies', type: 'number', half: true },
]

function Books() {
  const admin = useUser().role === 'ADMIN'
  const today = useToday()
  const filters = useFilters()
  const [open, setOpen] = useState<Book | 'new' | null>(null)
  const [lending, setLending] = useState<Book | null>(null)
  const query = useGet<Paged<Book>>('/books', { q: filters.get('q'), page: filters.page }, { keep: true })
  const save = useSend((body: Values) => open === 'new' ? send('POST', '/books', body) : send('PUT', `/books/${(open as Book).id}`, body), {
    done: 'Book saved', quiet: true, onDone: () => setOpen(null),
  })
  const lend = useSend((body: Values) => send('POST', '/loans', { ...body, book_id: lending!.id }), { done: 'Book lent', quiet: true, onDone: () => setLending(null) })
  return (
    <>
      <div className="mb-4 flex flex-wrap justify-between gap-2">
        <SearchBox label="Title, author or ISBN" value={filters.get('q')} onChange={(q) => filters.set({ q })} />
        {admin && <Button onClick={() => setOpen('new')}><PlusIcon /> Add book</Button>}
      </div>
      <Loaded query={query}>
        {(data) => (
          <>
            <DataTable
              label="Books" rows={data.items} rowKey={(b) => b.id} empty={<Empty title={filters.get('q') ? 'No books match' : 'The catalogue is empty'} />}
              columns={[
                { head: 'Title', className: 'whitespace-normal min-w-48', cell: (b) => <><span className="font-medium">{b.title}</span><span className="block text-muted-foreground">{b.author}</span></> },
                { head: 'Shelf', cell: (b) => b.shelf },
                { head: 'On the shelf', cell: (b) => b.available ? `${b.available} of ${b.copies}` : <Tag tone="bad">All out</Tag> },
                ...(admin ? [{
                  head: '', right: true,
                  cell: (b: Book) => (
                    <span className="inline-flex gap-1">
                      <Button size="sm" variant="outline" disabled={!b.available} onClick={() => setLending(b)}>Lend</Button>
                      <Button size="sm" variant="ghost" onClick={() => setOpen(b)}>Edit</Button>
                      <Confirm
                        trigger={<Button size="sm" variant="ghost">Delete</Button>} title={`Delete ${b.title}?`} body="Books that have ever been lent are kept, so the borrowing history stays complete. Set copies to 0 instead."
                        action="Delete book" done="Book deleted" run={() => send('DELETE', `/books/${b.id}`)}
                      />
                    </span>
                  ),
                }] : []),
              ]}
            />
            <Pager data={data} noun={['title', 'titles']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
      {open && (
        <FormDialog
          title={open === 'new' ? 'Add a book' : `Edit ${open.title}`} submit="Save book" fields={BOOK} onClose={() => setOpen(null)} onSave={save.mutateAsync}
          initial={open === 'new' ? { copies: 1 } : Object.fromEntries(BOOK.map((f) => [f.name, open[f.name as keyof Book]]))}
        />
      )}
      {lending && (
        <FormDialog
          title={`Lend ${lending.title}`} submit="Lend book" onClose={() => setLending(null)} onSave={lend.mutateAsync} initial={{ due_on: addDays(today, 14) }}
          fields={[{ name: 'student_id', label: 'Student', type: 'student' }, { name: 'due_on', label: 'Due back', type: 'date' }]}
        />
      )}
    </>
  )
}

function Loans() {
  const filters = useFilters()
  const status = filters.get('status') || 'out'
  const query = useGet<Paged<Loan>>('/loans', { status, page: filters.page }, { keep: true })
  const back = useSend((id: number) => send('POST', `/loans/${id}/return`), { done: 'Book returned' })
  return (
    <>
      <div className="mb-4">
        <Pick
          label="Show" value={status} onChange={(v) => filters.set({ status: v === 'out' ? '' : String(v) })}
          options={[{ value: 'out', label: 'On loan' }, { value: 'overdue', label: 'Overdue' }, { value: 'returned', label: 'Returned' }]}
        />
      </div>
      <Loaded query={query}>
        {(data) => (
          <>
            <DataTable
              label="Loans" rows={data.items} rowKey={(l) => l.id} empty={<Empty title={status === 'overdue' ? 'Nothing is overdue' : 'No loans here'} />}
              columns={[
                { head: 'Book', cell: (l) => <span className="font-medium">{l.book}</span> }, { head: 'Student', cell: (l) => <StudentLink student={l.student} /> },
                { head: 'Lent', cell: (l) => fmtDate(l.issued_on) },
                { head: 'Due back', cell: (l) => l.overdue ? <Tag tone="bad">{fmtDate(l.due_on)}, overdue</Tag> : fmtDate(l.due_on) },
                { head: '', right: true, cell: (l) => l.returned_on ? `Returned ${fmtDate(l.returned_on)}` : <Button size="sm" variant="outline" disabled={back.isPending} onClick={() => back.mutate(l.id)}>Mark returned</Button> },
              ]}
            />
            <Pager data={data} noun={['loan', 'loans']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
    </>
  )
}

export function Library() {
  const admin = useUser().role === 'ADMIN'
  const filters = useFilters()
  if (!admin) return <><PageHead title="Library" /><Books /></>
  return (
    <>
      <PageHead title="Library" />
      <Tabs value={filters.get('tab') || 'books'} onValueChange={(tab) => filters.set({ tab: tab === 'books' ? '' : tab, q: '', status: '' })}>
        <div className="mb-5 border-b pb-1.5"><TabsList variant="line"><TabsTrigger value="books">Books</TabsTrigger><TabsTrigger value="loans">Loans</TabsTrigger></TabsList></div>
        <TabsContent value="books"><Books /></TabsContent><TabsContent value="loans"><Loans /></TabsContent>
      </Tabs>
    </>
  )
}

// ------------------------------------------------------------------ setup

type Room = {
  id: number; name: string; class_teacher_id: number | null; class_teacher: string | null; subject_ids: number[]; subjects: string[]
  sections: { id: number; name: string; students: number }[]
}

function Classes() {
  const options = useOptions().data
  const [open, setOpen] = useState<{ room: number; id?: number; name?: string } | null>(null)
  const save = useSend((body: Values) => {
    const full = { ...body, classroom_id: open!.room }
    return open!.id ? send('PUT', `/sections/${open!.id}`, full) : send('POST', '/sections', full)
  }, { done: 'Section saved', quiet: true, onDone: () => setOpen(null) })
  const drop = useSend((id: number) => send('DELETE', `/sections/${id}`), { done: 'Section deleted', onDone: () => setOpen(null) })
  return (
    <>
      <Records<Room>
        path="/classrooms" noun="class" name={(c) => c.name} empty="Add a class such as Grade 9, then its sections."
        fields={[
          { name: 'name', label: 'Name', max: 100 },
          { name: 'class_teacher_id', label: 'Class teacher', type: 'select', optional: true, options: choices(options?.teachers), hint: 'Sees the whole class and answers its leave requests.' },
          { name: 'subject_ids', label: 'Subjects', type: 'checks', options: choices(options?.subjects) },
        ]}
        columns={[
          { head: 'Class', cell: (c) => <span className="font-medium">{c.name}</span> },
          {
            head: 'Sections and students',
            cell: (c) => (
              <span className="flex flex-wrap gap-1.5">
                {c.sections.map((s) => (
                  <Button key={s.id} variant="outline" size="sm" aria-label={`Edit section ${s.name}`} onClick={() => setOpen({ room: c.id, id: s.id, name: s.name })}>
                    {s.name} <span className="text-muted-foreground">{s.students}</span>
                  </Button>
                ))}
                <Button variant="ghost" size="sm" onClick={() => setOpen({ room: c.id })}><PlusIcon /> Section</Button>
              </span>
            ),
          },
          { head: 'Class teacher', cell: (c) => c.class_teacher ?? <span className="text-muted-foreground">None</span> },
          { head: 'Subjects', cell: (c) => c.subjects.length, right: true },
        ]}
      />
      {open && (
        <FormDialog
          title={open.id ? `Edit section ${open.name}` : 'Add a section'} submit={open.id ? 'Save changes' : 'Add section'} initial={{ name: open.name }}
          fields={[{ name: 'name', label: 'Name', max: 50, hint: 'Usually a letter, such as A.' }]} onClose={() => setOpen(null)} onSave={save.mutateAsync}
          description={open.id ? <Button variant="link" className="h-auto p-0 text-destructive" disabled={drop.isPending} onClick={() => drop.mutate(open.id!)}>Delete this section</Button> : undefined}
        />
      )}
    </>
  )
}

type Enrolment = { id: number; student: StudentRef; student_id: number; year_id: number; year: string; section_id: number; section: SectionRef; roll_number: number }

function Enrolments() {
  const filters = useFilters()
  const options = useOptions().data
  const [open, setOpen] = useState<Enrolment | 'new' | 'promote' | null>(null)
  const current = options?.years.find((y) => y.is_current)?.id
  const year = filters.get('year') || String(current ?? '')
  const query = useGet<Paged<Enrolment>>(options ? '/enrollments' : null, { year_id: year, section_id: filters.get('section'), page: filters.page, size: 50 }, { keep: true })
  const save = useSend(
    (body: Values) => {
      if (open === 'new') return send('POST', '/enrollments', body)
      const e = open as Enrolment
      return send('PUT', `/enrollments/${e.id}`, { ...body, student_id: e.student_id, year_id: e.year_id })
    },
    { done: 'Enrolment saved', quiet: true, onDone: () => setOpen(null) },
  )
  const promote = useSend((body: Values) => send<{ promoted: number }>('POST', '/enrollments/promote', body), {
    done: ({ promoted }) => promoted ? `${plural(promoted, 'student')} moved up` : 'Everyone was already enrolled', quiet: true, onDone: () => setOpen(null),
  })
  const place: Field[] = [
    { name: 'section_id', label: 'Class', type: 'select', half: true, options: choices(options?.sections) },
    { name: 'roll_number', label: 'Roll number', type: 'number', half: true },
  ]
  return (
    <>
      <div className="mb-4 flex flex-wrap gap-2">
        <Pick label="Year" value={year} options={choices(options?.years)} onChange={(v) => filters.set({ year: String(v ?? '') })} />
        <Pick label="Class" none="Every class" value={filters.get('section')} options={choices(options?.sections)} onChange={(v) => filters.set({ section: String(v ?? '') })} />
        <Button variant="outline" className="ml-auto" onClick={() => setOpen('promote')}><ArrowRightIcon /> Move a class up</Button>
        <Button onClick={() => setOpen('new')}><PlusIcon /> Enrol a student</Button>
      </div>
      <Loaded query={query}>
        {(data) => (
          <>
            <DataTable
              label="Enrolments" rows={data.items} rowKey={(e) => e.id} empty={<Empty title="No one is enrolled here" />}
              columns={[
                { head: 'Class', cell: (e) => e.section.label }, { head: 'Roll', right: true, cell: (e) => e.roll_number, className: 'w-14' },
                { head: 'Student', cell: (e) => <StudentLink student={e.student} /> }, { head: 'Year', cell: (e) => e.year },
                {
                  head: '', right: true,
                  cell: (e) => (
                    <span className="inline-flex gap-1">
                      <Button size="sm" variant="outline" onClick={() => setOpen(e)}>Change class</Button>
                      <Confirm
                        trigger={<Button size="sm" variant="ghost">Delete</Button>} title={`Remove ${e.student.name} from ${e.section.label}?`}
                        body="This only works while there is no attendance, marks or fees for it." action="Remove" done="Enrolment removed" run={() => send('DELETE', `/enrollments/${e.id}`)}
                      />
                    </span>
                  ),
                },
              ]}
            />
            <Pager data={data} noun={['enrolment', 'enrolments']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
      {open === 'promote' ? (
        <FormDialog
          title="Move a class up" submit="Move students" onClose={() => setOpen(null)} initial={{ from_year_id: current }} onSave={promote.mutateAsync}
          description="Enrols every active student from one class into a class for another year, in roll order. Last year's records stay as they are."
          fields={[
            { name: 'from_year_id', label: 'From year', type: 'select', half: true, options: choices(options?.years) },
            { name: 'from_section_id', label: 'From class', type: 'select', half: true, options: choices(options?.sections) },
            { name: 'to_year_id', label: 'To year', type: 'select', half: true, options: choices(options?.years) },
            { name: 'to_section_id', label: 'To class', type: 'select', half: true, options: choices(options?.sections) },
          ]}
        />
      ) : open && (
        <FormDialog
          title={open === 'new' ? 'Enrol a student' : `Change class for ${open.student.name}`} submit={open === 'new' ? 'Enrol student' : 'Save changes'}
          onClose={() => setOpen(null)} onSave={save.mutateAsync}
          initial={open === 'new' ? { year_id: Number(year) || null, section_id: Number(filters.get('section')) || null } : { section_id: open.section_id, roll_number: open.roll_number }}
          fields={open === 'new' ? [
            { name: 'student_id', label: 'Student', type: 'student' }, { name: 'year_id', label: 'School year', type: 'select', options: choices(options?.years) }, ...place,
          ] : place}
        />
      )}
    </>
  )
}

type Assignment = { id: number; teacher_id: number; year_id: number; section_id: number; subject_id: number; teacher: string; year: string; section: SectionRef; subject: string }
type Scale = { id: number; name: string; grade: string; min_percentage: Num; max_percentage: Num; grade_point: Num | null }

export function Setup() {
  const filters = useFilters()
  const options = useOptions().data
  const strong = (text: string) => <span className="font-medium">{text}</span>
  const tabs: [string, string, React.ReactNode][] = [
    ['classes', 'Classes', <Classes />],
    ['subjects', 'Subjects', (
      <Records<Subject>
        path="/subjects" noun="subject" name={(s) => s.name} empty="Subjects are shared by every class that teaches them."
        fields={[{ name: 'name', label: 'Name', max: 100 }, { name: 'code', label: 'Code', max: 20, hint: 'Short and unique, such as MATH.' }]}
        columns={[{ head: 'Subject', cell: (s) => strong(s.name) }, { head: 'Code', cell: (s) => s.code }]}
      />
    )],
    ['years', 'School years', (
      <Records<Year>
        path="/years" noun="school year" name={(y) => y.name} empty="Registers, exams and fees all belong to a school year."
        fields={[
          { name: 'name', label: 'Name', max: 100, hint: 'Such as 2026-2027.' }, { name: 'start_date', label: 'First day', type: 'date', half: true },
          { name: 'end_date', label: 'Last day', type: 'date', half: true }, { name: 'is_current', label: 'This is the current year', type: 'switch', hint: 'Only one year can be current. Choosing this replaces the other.' },
        ]}
        columns={[
          { head: 'Year', cell: (y) => strong(y.name) }, { head: 'First day', cell: (y) => fmtDate(y.start_date) }, { head: 'Last day', cell: (y) => fmtDate(y.end_date) },
          { head: 'Current', cell: (y) => y.is_current && <Tag tone="good">Current</Tag> },
        ]}
      />
    )],
    ['enrolments', 'Enrolments', <Enrolments />],
    ['teaching', 'Who teaches what', (
      <Records<Assignment>
        path="/assignments" noun="teaching assignment" name={(a) => `${a.subject} in ${a.section.label}`} empty="Teachers can only open the classes they are assigned to."
        blank={{ year_id: options?.years.find((y) => y.is_current)?.id }}
        fields={[
          { name: 'teacher_id', label: 'Teacher', type: 'select', half: true, options: choices(options?.teachers) }, { name: 'subject_id', label: 'Subject', type: 'select', half: true, options: choices(options?.subjects) },
          { name: 'section_id', label: 'Class', type: 'select', half: true, options: choices(options?.sections) }, { name: 'year_id', label: 'School year', type: 'select', half: true, options: choices(options?.years) },
        ]}
        columns={[{ head: 'Class', cell: (a) => a.section.label }, { head: 'Subject', cell: (a) => a.subject }, { head: 'Teacher', cell: (a) => strong(a.teacher) }, { head: 'Year', cell: (a) => a.year }]}
      />
    )],
    ['grades', 'Grades', (
      <Records<Scale>
        path="/grade-scales" noun="grade" name={(g) => g.grade} empty="Until you add your own, the standard scale is used: A+ from 90, A from 80, B+ from 70, B from 60, C from 50, D from 40 and F below."
        fields={[
          { name: 'name', label: 'Name', max: 50, half: true, hint: 'Such as Distinction.' }, { name: 'grade', label: 'Grade', max: 5, half: true, hint: 'Such as A+.' },
          { name: 'min_percentage', label: 'From %', type: 'number', half: true }, { name: 'max_percentage', label: 'To %', type: 'number', half: true },
          { name: 'grade_point', label: 'Grade points', type: 'number', optional: true, half: true },
        ]}
        columns={[
          { head: 'Grade', cell: (g) => strong(g.grade) }, { head: 'Name', cell: (g) => g.name }, { head: 'From', right: true, cell: (g) => `${Number(g.min_percentage)}%` },
          { head: 'To', right: true, cell: (g) => `${Number(g.max_percentage)}%` }, { head: 'Points', right: true, cell: (g) => g.grade_point === null ? '' : Number(g.grade_point) },
        ]}
      />
    )],
  ]
  return (
    <>
      <PageHead title="Classes and setup" />
      <Tabs value={filters.get('tab') || 'classes'} onValueChange={(tab) => filters.set({ tab, year: '', section: '' })}>
        <div className="mb-5 overflow-x-auto border-b pb-1.5">
          <TabsList variant="line">{tabs.map(([key, label]) => <TabsTrigger key={key} value={key}>{label}</TabsTrigger>)}</TabsList>
        </div>
        {tabs.map(([key, , body]) => <TabsContent key={key} value={key}>{body}</TabsContent>)}
      </Tabs>
    </>
  )
}

// ------------------------------------------------------------------ change history

type Entry = { id: number; at: string; actor_name: string; action: string; entity: string; entity_id: string; changes: Record<string, unknown> }
const ENTITIES = [
  'students', 'teachers', 'users', 'guardianships', 'enrollments', 'attendance', 'leave_requests', 'exams', 'exam_subjects', 'marks', 'student_fees', 'payments',
  'fee_structures', 'fee_types', 'notices', 'homework', 'homework_submissions', 'behaviour_notes', 'timetable_entries', 'calendar_events', 'books', 'book_loans',
  'classrooms', 'sections', 'subjects', 'academic_years', 'teaching_assignments', 'grade_scales',
]
const show = (value: unknown) => value === null || value === '' ? 'empty' : typeof value === 'object' ? JSON.stringify(value) : String(value)

function Changes({ entry }: { entry: Entry }) {
  const pairs = Object.entries(entry.changes)
  if (!pairs.length) return null
  return (
    <details>
      <summary className="cursor-pointer">{plural(pairs.length, 'detail')}</summary>
      <ul className="max-w-lg pt-1 text-sm break-words text-muted-foreground">
        {pairs.map(([key, value]) => (
          <li key={key}>
            {sentence(key)}: {entry.action === 'updated' && Array.isArray(value) ? `${show(value[0])} changed to ${show(value[1])}` : show(value)}
          </li>
        ))}
      </ul>
    </details>
  )
}

export function History() {
  const filters = useFilters()
  const query = useGet<Paged<Entry>>('/audit', { entity: filters.get('entity'), q: filters.get('q'), page: filters.page, size: 50 }, { keep: true })
  return (
    <>
      <PageHead title="Change history" lead="Who changed what, and when. Entries are written automatically and cannot be edited here." />
      <div className="mb-4 flex flex-wrap gap-2">
        <SearchBox label="Changed by" value={filters.get('q')} onChange={(q) => filters.set({ q })} />
        <Pick label="Record" none="Every kind of record" value={filters.get('entity')} options={ENTITIES.map((e) => ({ value: e, label: sentence(e) }))} onChange={(v) => filters.set({ entity: String(v ?? '') })} />
      </div>
      <Loaded query={query}>
        {(data) => (
          <>
            <DataTable
              label="Changes" rows={data.items} rowKey={(e) => e.id} empty={<Empty title="No changes recorded" />}
              columns={[
                { head: 'When', cell: (e) => fmtMoment(e.at), className: 'align-top' }, { head: 'Who', cell: (e) => <span className="font-medium">{e.actor_name}</span>, className: 'align-top' },
                { head: 'What', cell: (e) => `${sentence(e.action)} ${e.entity.replaceAll('_', ' ')} ${e.entity_id}`, className: 'align-top' },
                { head: 'Details', className: 'min-w-56 whitespace-normal', cell: (e) => <Changes entry={e} /> },
              ]}
            />
            <Pager data={data} noun={['change', 'changes']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
    </>
  )
}

// ------------------------------------------------------------------ your account

function TeacherPhoto({ id }: { id: number }) {
  const { data } = useGet<Teacher>(`/teachers/${id}`)
  return data ? <PhotoEditor kind="teachers" person={data} /> : null
}

export function AccountPage() {
  const user = useUser()
  const student = user.role === 'STUDENT' ? user.students[0] : undefined
  const contact = useGet<Values>('/me/contact')
  const save = useSend((body: Values) => send('PUT', '/me/contact', { ...contact.data, ...body }), { done: 'Details saved', quiet: true })
  const others = useSend(() => send('POST', '/auth/logout-others'), { done: 'Other devices signed out' })
  const fields: Field[] = [
    { name: 'email', label: 'Email', type: 'email', half: true, optional: true, autoComplete: 'email', hint: 'Used to reset a forgotten password.' },
    { name: 'phone', label: 'Phone', type: 'tel', half: true, optional: true, autoComplete: 'tel', max: 20 },
    ...(student || user.teacher_id ? [{ name: 'address', label: 'Address', type: 'textarea', optional: true, max: 1000 } as Field] : []),
    ...(student ? [
      { name: 'date_of_birth', label: 'Date of birth', type: 'date', optional: true, half: true }, { name: 'guardian_name', label: 'Guardian', optional: true, half: true, max: 150 },
      { name: 'guardian_phone', label: 'Guardian phone', type: 'tel', optional: true, half: true, max: 20 },
    ] as Field[] : []),
  ]
  return (
    <>
      <PageHead title="Your account" lead={`${user.name}, signed in as ${user.username}`} />
      <div className="grid gap-x-12 gap-y-9 lg:grid-cols-2">
        <div className="grid content-start gap-6">
          {student && <PhotoEditor kind="students" person={student} />}
          {user.teacher_id && <TeacherPhoto id={user.teacher_id} />}
          <Section title="Contact details">
            <Loaded query={contact}>{(data) => <RecordForm className="pt-3" fields={fields} initial={data} submit="Save details" onSave={save.mutateAsync} />}</Loaded>
          </Section>
        </div>
        <div className="grid content-start gap-9">
          <Section title="Password"><div className="pt-3"><PasswordForm /></div></Section>
          <Section title="Other devices">
            <p className="py-3 text-muted-foreground">Signed in on a shared computer and forgot to sign out? This ends every session except this one.</p>
            <Button variant="outline" disabled={others.isPending} onClick={() => others.mutate()}>Sign out everywhere else</Button>
          </Section>
        </div>
      </div>
    </>
  )
}
