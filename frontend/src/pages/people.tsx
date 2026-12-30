import { useState } from 'react'
import { CameraIcon, DownloadIcon, PlusIcon, UploadIcon } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router'
import { Confirm, FormDialog, PasswordSlip, Pick, SearchBox, choices, type Field, type Values } from '@/components/app/form'
import {
  DataTable, Empty, Facts, Loaded, PageHead, Pager, Photo, Section, StudentLink, Tag, useFilters,
} from '@/components/app/page'
import {
  AttendanceRecord, FeesRecord, HomeworkRecord, LibraryRecord, NotesRecord, ResultsRecord, TimetableRecord,
  lastSeen,
} from '@/components/app/record'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { download, message, send, useGet, useOptions, useSend, useUser } from '@/lib/api'
import { fmtDate, plural, sentence, useToday } from '@/lib/format'
import type { Account, Paged, Risk, Slip, StudentDetail, StudentRef, StudentRow, Teacher } from '@/lib/types'

const PERSON: Field[] = [
  { name: 'first_name', label: 'First name', half: true, max: 150 },
  { name: 'last_name', label: 'Last name', half: true, optional: true, max: 150 },
  { name: 'username', label: 'Username', half: true, max: 150 },
  { name: 'email', label: 'Email', type: 'email', half: true, optional: true },
  { name: 'phone', label: 'Phone', type: 'tel', half: true, optional: true, max: 20 },
]
const ADDRESS: Field = { name: 'address', label: 'Address', type: 'textarea', optional: true, max: 1000 }
const STUDENT: Field[] = [
  { name: 'admission_number', label: 'Admission number', half: true, max: 30 },
  { name: 'admission_date', label: 'Admission date', type: 'date', half: true },
  ...PERSON,
  { name: 'date_of_birth', label: 'Date of birth', type: 'date', half: true, optional: true },
  { name: 'guardian_name', label: 'Guardian', half: true, optional: true, max: 150 },
  { name: 'guardian_phone', label: 'Guardian phone', type: 'tel', half: true, optional: true, max: 20 },
  ADDRESS,
]
const TEACHER: Field[] = [
  { name: 'employee_id', label: 'Employee ID', half: true, max: 30 },
  { name: 'joining_date', label: 'Joining date', type: 'date', half: true },
  ...PERSON,
  { name: 'qualification', label: 'Qualification', half: true, optional: true, max: 150 },
  ADDRESS,
  { name: 'can_publish_notices', label: 'Can publish notices', type: 'switch' },
]
const STATES = [{ value: 'active', label: 'Active' }, { value: 'inactive', label: 'Inactive' }]
const PASSWORD_NOTE = 'A temporary password is created for you to pass on.'

const only = (fields: Field[], source: Values) =>
  Object.fromEntries(fields.map((field) => [field.name, source[field.name]]))

// ------------------------------------------------------------------ students

type ImportReport = {
  rows: number
  valid: number
  problems: { line: number; name: string; errors: string[] }[]
  created: { name: string; username: string; temporary_password: string }[]
}

function ImportStudents({ onClose }: { onClose: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const run = useSend((dry: boolean) => {
    const form = new FormData()
    form.set('file', file!)
    return send<ImportReport>('POST', `/students/import?dry_run=${dry}`, form)
  }, { quiet: true })
  const report = run.data
  const created = report?.created ?? []
  const savePasswords = () => {
    const safe = (text: string) => `"${(/^[=+\-@\t\r]/.test(text) ? `'${text}` : text).replaceAll('"', '""')}"`
    const rows = [['Name', 'Username', 'Temporary password'], ...created.map((c) => [c.name, c.username, c.temporary_password])]
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob(['\ufeff', rows.map((r) => r.map(safe).join(',')).join('\r\n')], { type: 'text/csv' }))
    link.download = 'new-student-passwords.csv'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 10_000)
  }
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle className="text-lg font-bold">Import students</DialogTitle>
          <DialogDescription>
            Fill in the template, save it as CSV and check it here. Nothing is added until every row is right.
          </DialogDescription>
        </DialogHeader>
        {created.length ? (
          <div className="grid gap-4">
            <p role="status">
              <strong>{plural(created.length, 'student')} added.</strong> Save their temporary passwords now. They are not
              shown again.
            </p>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={onClose}>Close</Button>
              <Button onClick={savePasswords}><DownloadIcon /> Save passwords</Button>
            </div>
          </div>
        ) : (
          <div className="grid gap-4">
            <Button variant="link" className="justify-self-start px-0" onClick={() => void download('/students/import/template')}>
              <DownloadIcon /> Download the template
            </Button>
            <Input
              type="file" accept=".csv,text/csv" aria-label="CSV file"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null)
                run.reset()
              }}
            />
            {run.error && <p role="alert" className="border-l-4 border-destructive pl-3 font-medium">{message(run.error)}</p>}
            {report && (
              <div role="status">
                <p className="font-medium">{report.valid} of {plural(report.rows, 'row')} ready.</p>
                <ul className="mt-2 max-h-56 overflow-y-auto">
                  {report.problems.map((p) => (
                    <li key={p.line} className="border-b py-1.5">
                      <span className="font-medium">Line {p.line}{p.name && `, ${p.name}`}:</span> {p.errors.join(' ')}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <div className="flex justify-end gap-2">
              <Button variant="outline" disabled={!file || run.isPending} onClick={() => run.mutate(true)}>Check file</Button>
              <Button disabled={!report || report.problems.length > 0 || run.isPending} onClick={() => run.mutate(false)}>
                {run.isPending ? 'Working…' : 'Add students'}
              </Button>
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}

export function Students() {
  const admin = useUser().role === 'ADMIN'
  const today = useToday()
  const navigate = useNavigate()
  const filters = useFilters()
  const options = useOptions().data
  const [open, setOpen] = useState<'' | 'add' | 'import'>('')
  const [slip, setSlip] = useState<(Slip & { id: number }) | null>(null)
  const params = {
    q: filters.get('q'), status: filters.get('status') || 'active', section_id: filters.get('section'),
    year_id: filters.get('year'), sort: filters.get('sort') || 'name',
  }
  if (params.status === 'any') params.status = ''
  const query = useGet<Paged<StudentRow>>('/students', { ...params, page: filters.page }, { keep: true })
  return (
    <>
      <PageHead title="Students">
        <Button variant="outline" onClick={() => void download('/students/export', params)}><DownloadIcon /> Export</Button>
        {admin && <Button variant="outline" onClick={() => setOpen('import')}><UploadIcon /> Import</Button>}
        {admin && <Button onClick={() => setOpen('add')}><PlusIcon /> Add student</Button>}
      </PageHead>
      <div className="mb-4 flex flex-wrap gap-2">
        <SearchBox label="Name or admission number" value={filters.get('q')} onChange={(q) => filters.set({ q })} />
        <Pick
          label="Class" none="Every class" value={filters.get('section')} options={choices(options?.sections)}
          onChange={(v) => filters.set({ section: String(v ?? '') })}
        />
        <Pick
          label="Year" none="Any year" value={filters.get('year')} options={choices(options?.years)}
          onChange={(v) => filters.set({ year: String(v ?? '') })}
        />
        <Pick
          label="Status" value={filters.get('status') || 'active'} options={[...STATES, { value: 'any', label: 'Active and inactive' }]}
          onChange={(v) => filters.set({ status: v === 'active' ? '' : String(v) })}
        />
      </div>
      <Loaded query={query} rows={10}>
        {(data) => (
          <>
            <DataTable
              label="Students" rows={data.items} rowKey={(s) => s.id}
              sort={params.sort} onSort={(sort) => filters.set({ sort })}
              empty={<Empty title="No students match">{admin ? 'Change the filters, or add a student.' : 'You see the students in classes you teach.'}</Empty>}
              columns={[
                {
                  head: 'Name', sort: 'name',
                  cell: (s) => (
                    <span className="flex items-center gap-2.5"><Photo person={s} /> <StudentLink student={s} /></span>
                  ),
                },
                { head: 'Class', cell: (s) => s.enrollment?.section.label ?? <span className="text-muted-foreground">Not enrolled</span> },
                { head: 'Roll', right: true, cell: (s) => s.enrollment?.roll_number },
                { head: 'Admission no.', sort: 'admission', cell: (s) => s.admission_number },
                { head: 'Guardian', cell: (s) => s.guardian_name, className: 'max-md:hidden' },
                { head: 'Phone', cell: (s) => s.guardian_phone, className: 'max-lg:hidden' },
                ...(params.status === 'active' ? [] : [{
                  head: 'Status', cell: (s: StudentRow) => <Tag tone={s.is_active ? 'good' : 'plain'}>{s.is_active ? 'Active' : 'Inactive'}</Tag>,
                }]),
              ]}
            />
            <Pager data={data} noun={['student', 'students']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
      {open === 'import' && <ImportStudents onClose={() => setOpen('')} />}
      {open === 'add' && (
        <FormDialog
          wide title="Add a student" description={PASSWORD_NOTE} submit="Add student" fields={STUDENT}
          initial={{ admission_date: today }} onClose={() => setOpen('')}
          onSave={async (body) => {
            const made = await send<StudentDetail & Slip>('POST', '/students', body)
            setOpen('')
            setSlip({ id: made.id, username: made.account.username, temporary_password: made.temporary_password })
          }}
        />
      )}
      {slip && <PasswordSlip slip={slip} onClose={() => void navigate(`/students/${slip.id}`)} />}
    </>
  )
}

function PhotoEditor({ kind, person }: { kind: 'students' | 'teachers'; person: { id: number; name: string; has_photo: boolean } }) {
  const [round, setRound] = useState(0)
  const save = useSend((file: File) => {
    const form = new FormData()
    form.set('photo', file)
    return send('PUT', `/photos/${kind}/${person.id}`, form)
  }, { done: 'Photo saved', onDone: () => setRound(round + 1) })
  const drop = useSend(() => send('DELETE', `/photos/${kind}/${person.id}`), { done: 'Photo removed' })
  return (
    <div className="flex items-center gap-3">
      <Photo key={round} person={person} kind={kind} className="size-20 text-xl" />
      <div className="grid justify-items-start gap-1">
        <Button variant="outline" size="sm" asChild>
          <label className="cursor-pointer focus-within:ring-3 focus-within:ring-ring/50">
            <CameraIcon /> {person.has_photo ? 'Change photo' : 'Add photo'}
            <input
              type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" disabled={save.isPending}
              onChange={(e) => {
                const file = e.target.files?.[0]
                e.target.value = ''
                if (file) save.mutate(file)
              }}
            />
          </label>
        </Button>
        {person.has_photo && <Button variant="ghost" size="sm" onClick={() => drop.mutate()}>Remove</Button>}
      </div>
    </div>
  )
}
export { PhotoEditor }

/** Reset a password or switch an account on and off. */
export function AccountActions({ account }: { account: Account }) {
  const me = useUser()
  const [slip, setSlip] = useState<Slip | null>(null)
  if (account.id === me.id) return null
  return (
    <>
      <Confirm
        trigger={<Button variant="outline" size="sm">Reset password</Button>} destructive={false}
        title={`Reset the password for ${account.name}?`}
        body="They are signed out everywhere and need the new temporary password to get back in."
        action="Reset password" done="Password reset"
        run={async () => setSlip(await send<Slip>('POST', `/users/${account.id}/reset-password`))}
      />
      <Confirm
        trigger={<Button variant="outline" size="sm">{account.is_active ? 'Deactivate' : 'Reactivate'}</Button>}
        title={`${account.is_active ? 'Deactivate' : 'Reactivate'} ${account.name}?`}
        destructive={account.is_active}
        body={account.is_active
          ? 'They can no longer sign in and drop off class lists. Their records are kept.'
          : 'They can sign in again and return to class lists.'}
        action={account.is_active ? 'Deactivate' : 'Reactivate'}
        done={account.is_active ? 'Account deactivated' : 'Account reactivated'}
        run={() => send('PUT', `/users/${account.id}/active`, { is_active: !account.is_active })}
      />
      {slip && <PasswordSlip slip={slip} onClose={() => setSlip(null)} />}
    </>
  )
}

function Parents({ student }: { student: StudentDetail }) {
  const [adding, setAdding] = useState(false)
  const [slip, setSlip] = useState<Slip | null>(null)
  const add = useSend((body: Values) => send<Account & Slip>('POST', `/students/${student.id}/parents`, body), {
    done: 'Parent linked', quiet: true,
    onDone: (made) => {
      setAdding(false)
      if (made.temporary_password) setSlip(made)
    },
  })
  return (
    <Section title="Parent accounts" action={<Button variant="outline" size="sm" onClick={() => setAdding(true)}>Add a parent</Button>}>
      {student.parents.length ? student.parents.map((p) => (
        <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 border-b py-2.5">
          <div>
            <p className="font-medium">{p.name}</p>
            <p className="text-sm text-muted-foreground">{[p.username, p.phone, p.email].filter(Boolean).join(', ')}</p>
          </div>
          <Confirm
            trigger={<Button variant="ghost" size="sm">Unlink</Button>} title={`Unlink ${p.name}?`}
            body={`They will no longer see ${student.name}'s record. Their account stays.`} action="Unlink" done="Parent unlinked"
            run={() => send('DELETE', `/students/${student.id}/parents/${p.id}`)}
          />
        </div>
      )) : <Empty title="No parent can see this record yet" />}
      {adding && (
        <FormDialog
          title="Add a parent" submit="Add parent" fields={PERSON} onClose={() => setAdding(false)}
          description="If they already have an account for another child, enter the same username to link it."
          initial={{ first_name: student.guardian_name, phone: student.guardian_phone }} onSave={add.mutateAsync}
        />
      )}
      {slip && <PasswordSlip slip={slip} onClose={() => setSlip(null)} />}
    </Section>
  )
}

export function Student() {
  const id = Number(useParams().id)
  const user = useUser()
  const admin = user.role === 'ADMIN'
  const filters = useFilters()
  const [editing, setEditing] = useState(false)
  const query = useGet<StudentDetail>(`/students/${id}`)
  const save = useSend((body: Values) => send('PUT', `/students/${id}`, body), {
    done: 'Changes saved', quiet: true, onDone: () => setEditing(false),
  })
  const tabs: [string, string, React.ReactNode][] = [
    ['attendance', 'Attendance', <AttendanceRecord id={id} />],
    ['results', 'Results', <ResultsRecord id={id} />],
    ['homework', 'Homework', <HomeworkRecord id={id} />],
    ['timetable', 'Timetable', <TimetableRecord id={id} />],
    ['notes', 'Conduct', <NotesRecord id={id} />],
    ['library', 'Library', <LibraryRecord id={id} />],
    ...(admin ? [['fees', 'Fees', <FeesRecord id={id} />] as [string, string, React.ReactNode]] : []),
  ]
  return (
    <Loaded query={query}>
      {(s) => (
        <>
          <PageHead
            title={s.name} back={{ to: '/students', label: 'Students' }}
            lead={
              <>
                {s.enrollment ? `${s.enrollment.section.label}, roll ${s.enrollment.roll_number}. ` : 'Not enrolled in a class. '}
                Admission number {s.admission_number}. {!s.is_active && <Tag tone="bad">Inactive</Tag>}
              </>
            }
          >
            {admin && <Button onClick={() => setEditing(true)}>Edit details</Button>}
          </PageHead>
          <Tabs value={filters.get('tab') || 'details'} onValueChange={(tab) => filters.set({ tab: tab === 'details' ? '' : tab })}>
            <div className="mb-6 overflow-x-auto border-b pb-1.5">
              <TabsList variant="line">
                <TabsTrigger value="details">Details</TabsTrigger>
                {tabs.map(([key, label]) => <TabsTrigger key={key} value={key}>{label}</TabsTrigger>)}
              </TabsList>
            </div>
            <TabsContent value="details">
              <div className="grid gap-x-12 gap-y-9 lg:grid-cols-2">
                <div className="grid content-start gap-6">
                  {admin ? <PhotoEditor kind="students" person={s} /> : <Photo person={s} className="size-20 text-xl" />}
                  <Facts items={[
                    ['Date of birth', s.date_of_birth && fmtDate(s.date_of_birth)],
                    ['Admitted', fmtDate(s.admission_date)],
                    ['Phone', s.account.phone], ['Email', s.account.email], ['Address', s.address],
                    ['Guardian', s.guardian_name], ['Guardian phone', s.guardian_phone],
                  ]} />
                </div>
                <div className="grid content-start gap-9">
                  <Section title="Classes">
                    {s.enrollments.length ? (
                      <Facts items={s.enrollments.map((e) => [e.year.name, `${e.section.label}, roll ${e.roll_number}`])} />
                    ) : (
                      <Empty title="Not enrolled yet">
                        {admin && <Link className="text-primary underline underline-offset-4" to="/setup?tab=enrolments">Enrol in a class</Link>}
                      </Empty>
                    )}
                  </Section>
                  {admin && <Parents student={s} />}
                  {admin && (
                    <Section title="Sign-in">
                      <Facts items={[['Username', s.account.username], ['Last signed in', lastSeen(s.account.last_login)]]} />
                      <div className="mt-3 flex flex-wrap gap-2"><AccountActions account={s.account} /></div>
                    </Section>
                  )}
                </div>
              </div>
            </TabsContent>
            {tabs.map(([key, , content]) => <TabsContent key={key} value={key} className="text-base">{content}</TabsContent>)}
          </Tabs>
          {editing && (
            <FormDialog
              wide title={`Edit ${s.name}`} submit="Save changes" fields={STUDENT} onClose={() => setEditing(false)}
              initial={only(STUDENT, { ...s.account, ...s })} onSave={save.mutateAsync}
            />
          )}
        </>
      )}
    </Loaded>
  )
}

export function Attention() {
  const query = useGet<Risk[]>('/insights/at-risk')
  return (
    <>
      <PageHead
        title="Needs attention"
        lead="Students whose attendance, marks, homework or conduct has slipped. The reasons are listed so you can judge for yourself."
      />
      <Loaded query={query}>
        {(rows) => (
          <DataTable
            label="Students who need attention" rows={rows} rowKey={(r) => r.student.id}
            empty={<Empty title="No one is flagged">That is good news. This list updates as registers, marks and homework come in.</Empty>}
            columns={[
              { head: 'Student', cell: (r) => <StudentLink student={r.student} /> },
              { head: 'Class', cell: (r) => r.section.label },
              { head: 'Priority', cell: (r) => <Tag tone={r.level === 'high' ? 'bad' : 'plain'}>{r.level === 'high' ? 'High' : 'Watch'}</Tag> },
              { head: 'Why', className: 'min-w-64 whitespace-normal', cell: (r) => `${r.reasons.map((x) => x.text).join('. ')}.` },
            ]}
          />
        )}
      </Loaded>
    </>
  )
}

// ------------------------------------------------------------------ teachers

export function Teachers() {
  const today = useToday()
  const navigate = useNavigate()
  const filters = useFilters()
  const [adding, setAdding] = useState(false)
  const [slip, setSlip] = useState<(Slip & { id: number }) | null>(null)
  const params = { q: filters.get('q'), status: filters.get('status'), sort: filters.get('sort') || 'name', page: filters.page }
  const query = useGet<Paged<Teacher>>('/teachers', params, { keep: true })
  return (
    <>
      <PageHead title="Teachers"><Button onClick={() => setAdding(true)}><PlusIcon /> Add teacher</Button></PageHead>
      <div className="mb-4 flex flex-wrap gap-2">
        <SearchBox label="Name or employee ID" value={filters.get('q')} onChange={(q) => filters.set({ q })} />
        <Pick label="Status" none="Active and inactive" value={filters.get('status')} options={STATES} onChange={(v) => filters.set({ status: String(v ?? '') })} />
      </div>
      <Loaded query={query}>
        {(data) => (
          <>
            <DataTable
              label="Teachers" rows={data.items} rowKey={(t) => t.id} sort={params.sort} onSort={(sort) => filters.set({ sort })}
              empty={<Empty title="No teachers match" />}
              columns={[
                {
                  head: 'Name', sort: 'name',
                  cell: (t) => (
                    <span className="flex items-center gap-2.5">
                      <Photo person={t} kind="teachers" />
                      <Link to={`/teachers/${t.id}`} className="font-medium hover:underline">{t.name}</Link>
                    </span>
                  ),
                },
                { head: 'Employee ID', sort: 'employee', cell: (t) => t.employee_id },
                {
                  head: 'Teaches', className: 'whitespace-normal min-w-48',
                  cell: (t) => [...new Set(t.assignments.filter((a) => a.is_current).map((a) => a.subject))].join(', ')
                    || <span className="text-muted-foreground">Nothing this year</span>,
                },
                { head: 'Phone', cell: (t) => t.account.phone, className: 'max-md:hidden' },
                { head: 'Status', cell: (t) => <Tag tone={t.is_active ? 'good' : 'plain'}>{t.is_active ? 'Active' : 'Inactive'}</Tag> },
              ]}
            />
            <Pager data={data} noun={['teacher', 'teachers']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
      {adding && (
        <FormDialog
          wide title="Add a teacher" description={PASSWORD_NOTE} submit="Add teacher" fields={TEACHER}
          initial={{ joining_date: today }} onClose={() => setAdding(false)}
          onSave={async (body) => {
            const made = await send<Teacher & Slip>('POST', '/teachers', body)
            setAdding(false)
            setSlip({ id: made.id, username: made.account.username, temporary_password: made.temporary_password })
          }}
        />
      )}
      {slip && <PasswordSlip slip={slip} onClose={() => void navigate(`/teachers/${slip.id}`)} />}
    </>
  )
}

export function TeacherPage() {
  const id = Number(useParams().id)
  const [editing, setEditing] = useState(false)
  const query = useGet<Teacher>(`/teachers/${id}`)
  const save = useSend((body: Values) => send('PUT', `/teachers/${id}`, body), {
    done: 'Changes saved', quiet: true, onDone: () => setEditing(false),
  })
  return (
    <Loaded query={query}>
      {(t) => (
        <>
          <PageHead
            title={t.name} back={{ to: '/teachers', label: 'Teachers' }}
            lead={<>{t.class_teacher_of?.length ? `Class teacher of ${t.class_teacher_of.join(' and ')}. ` : ''}Employee {t.employee_id}. {!t.is_active && <Tag tone="bad">Inactive</Tag>}</>}
          >
            <Button onClick={() => setEditing(true)}>Edit details</Button>
          </PageHead>
          <div className="grid gap-x-12 gap-y-9 lg:grid-cols-2">
            <div className="grid content-start gap-6">
              <PhotoEditor kind="teachers" person={t} />
              <Facts items={[
                ['Qualification', t.qualification], ['Joined', fmtDate(t.joining_date)], ['Phone', t.account.phone],
                ['Email', t.account.email], ['Address', t.address], ['Notices', t.can_publish_notices ? 'Can publish' : 'Can only read'],
              ]} />
            </div>
            <div className="grid content-start gap-9">
              <Section title="Classes and subjects" action={<Link className="text-primary underline underline-offset-4" to="/setup?tab=teaching">Change</Link>}>
                <DataTable
                  label="Teaching" rows={t.assignments} rowKey={(a) => a.id} empty={<Empty title="Not assigned to any class" />}
                  columns={[
                    { head: 'Class', cell: (a) => a.section.label }, { head: 'Subject', cell: (a) => a.subject },
                    { head: 'Year', cell: (a) => a.year },
                  ]}
                />
              </Section>
              <Section title="Sign-in">
                <Facts items={[['Username', t.account.username], ['Last signed in', lastSeen(t.account.last_login)]]} />
                <div className="mt-3 flex flex-wrap gap-2"><AccountActions account={t.account} /></div>
              </Section>
            </div>
          </div>
          {editing && (
            <FormDialog
              wide title={`Edit ${t.name}`} submit="Save changes" fields={TEACHER} onClose={() => setEditing(false)}
              initial={only(TEACHER, { ...t.account, ...t })} onSave={save.mutateAsync}
            />
          )}
        </>
      )}
    </Loaded>
  )
}

// ------------------------------------------------------------------ accounts

export function Accounts() {
  const filters = useFilters()
  const [adding, setAdding] = useState(false)
  const [slip, setSlip] = useState<Slip | null>(null)
  const query = useGet<Paged<Account & { children: StudentRef[] }>>(
    '/users', { q: filters.get('q'), role: filters.get('role'), page: filters.page }, { keep: true },
  )
  const add = useSend((body: Values) => send<Account & Slip>('POST', '/users', body), {
    done: 'Administrator added', quiet: true,
    onDone: (made) => {
      setAdding(false)
      setSlip(made)
    },
  })
  return (
    <>
      <PageHead title="Sign-in accounts" lead="Everyone who can sign in. Add students and teachers from their own pages, and parents from their child's.">
        <Button onClick={() => setAdding(true)}><PlusIcon /> Add administrator</Button>
      </PageHead>
      <div className="mb-4 flex flex-wrap gap-2">
        <SearchBox label="Name, username or email" value={filters.get('q')} onChange={(q) => filters.set({ q })} />
        <Pick
          label="Role" none="Every role" value={filters.get('role')} onChange={(v) => filters.set({ role: String(v ?? '') })}
          options={['ADMIN', 'TEACHER', 'STUDENT', 'PARENT'].map((r) => ({ value: r, label: r === 'ADMIN' ? 'Administrators' : `${sentence(r)}s` }))}
        />
      </div>
      <Loaded query={query}>
        {(data) => (
          <>
            <DataTable
              label="Accounts" rows={data.items} rowKey={(u) => u.id} empty={<Empty title="No accounts match" />}
              columns={[
                {
                  head: 'Name',
                  cell: (u) => (
                    <>
                      <span className="font-medium">{u.name}</span>
                      {u.children.length > 0 && <span className="block text-sm text-muted-foreground">Parent of {u.children.map((c) => c.name).join(', ')}</span>}
                    </>
                  ),
                },
                { head: 'Username', cell: (u) => u.username },
                { head: 'Role', cell: (u) => u.role === 'ADMIN' ? 'Administrator' : sentence(u.role) },
                { head: 'Last signed in', cell: (u) => lastSeen(u.last_login), className: 'max-md:hidden' },
                { head: 'Status', cell: (u) => <Tag tone={u.is_active ? 'good' : 'plain'}>{u.is_active ? 'Active' : 'Inactive'}</Tag> },
                { head: '', right: true, cell: (u) => <span className="inline-flex gap-2"><AccountActions account={u} /></span> },
              ]}
            />
            <Pager data={data} noun={['account', 'accounts']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
      {adding && (
        <FormDialog
          title="Add an administrator" description={`Administrators can see and change everything. ${PASSWORD_NOTE}`}
          submit="Add administrator" fields={PERSON} initial={{}} onClose={() => setAdding(false)} onSave={add.mutateAsync}
        />
      )}
      {slip && <PasswordSlip slip={slip} onClose={() => setSlip(null)} />}
    </>
  )
}
