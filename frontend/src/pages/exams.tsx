import { useState } from 'react'
import { DownloadIcon, PlusIcon, PrinterIcon } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router'
import { Confirm, FormDialog, Pick, choices, type Field, type Values } from '@/components/app/form'
import { DataTable, Empty, Facts, Loaded, PageHead, Pager, Section, StudentLink, Tag, useFilters } from '@/components/app/page'
import { MarksTable, outcomeTone } from '@/components/app/record'
import { Unsaved } from '@/components/app/unsaved'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { ApiError, download, send, useGet, useOptions, useSend, useSite, useUser } from '@/lib/api'
import { fmtDate, fmtRange, useToday } from '@/lib/format'
import type { Exam, Num, Options, Paged, Paper, Result, SectionRef, StudentRef } from '@/lib/types'

const examFields = (options?: Options): Field[] => [
  { name: 'name', label: 'Name', max: 150 },
  { name: 'year_id', label: 'School year', type: 'select', options: choices(options?.years) },
  { name: 'start_date', label: 'First day', type: 'date', half: true },
  { name: 'end_date', label: 'Last day', type: 'date', half: true },
  { name: 'is_published', label: 'Published', type: 'switch', hint: 'Students and parents see results only once published.' },
]

export function Exams() {
  const admin = useUser().role === 'ADMIN'
  const today = useToday()
  const filters = useFilters()
  const options = useOptions().data
  const [adding, setAdding] = useState(false)
  const query = useGet<Paged<Exam>>('/exams', { page: filters.page }, { keep: true })
  const add = useSend((body: Values) => send('POST', '/exams', body), { done: 'Exam added', quiet: true, onDone: () => setAdding(false) })
  return (
    <>
      <PageHead title="Exams and marks">{admin && <Button onClick={() => setAdding(true)}><PlusIcon /> Add exam</Button>}</PageHead>
      <Loaded query={query}>
        {(data) => (
          <>
            <DataTable
              label="Exams" rows={data.items} rowKey={(e) => e.id}
              empty={<Empty title="No exams yet">{admin ? 'Add one, then add a paper for each class and subject.' : 'Exams for your classes appear here.'}</Empty>}
              columns={[
                { head: 'Exam', cell: (e) => <Link to={`/exams/${e.id}`} className="font-medium hover:underline">{e.name}</Link> },
                { head: 'Year', cell: (e) => e.year }, { head: 'Dates', cell: (e) => fmtRange(e.start_date, e.end_date) },
                { head: 'Results', cell: (e) => <Tag tone={e.is_published ? 'good' : 'plain'}>{e.is_published ? 'Published' : 'Not published'}</Tag> },
              ]}
            />
            <Pager data={data} noun={['exam', 'exams']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
      {adding && options && (
        <FormDialog
          title="Add an exam" submit="Add exam" fields={examFields(options)} onClose={() => setAdding(false)} onSave={add.mutateAsync}
          initial={{ year_id: options.years.find((y) => y.is_current)?.id, start_date: today, end_date: today }}
        />
      )}
    </>
  )
}

export function ExamPage() {
  const id = Number(useParams().id)
  const admin = useUser().role === 'ADMIN'
  const navigate = useNavigate()
  const options = useOptions().data
  const [editing, setEditing] = useState(false)
  const [paper, setPaper] = useState<Paper | 'new' | null>(null)
  const query = useGet<Exam & { papers: Paper[] }>(`/exams/${id}`)
  const save = useSend((body: Values) => send('PUT', `/exams/${id}`, body), { done: 'Changes saved', quiet: true, onDone: () => setEditing(false) })
  const savePaper = useSend(
    (body: Values) => paper === 'new' ? send('POST', `/exams/${id}/papers`, body) : send('PUT', `/papers/${(paper as Paper).id}`, body),
    { done: 'Paper saved', quiet: true, onDone: () => setPaper(null) },
  )
  const paperFields: Field[] = [
    { name: 'section_id', label: 'Class', type: 'select', half: true, clears: ['subject_id'], options: choices(options?.sections) },
    {
      name: 'subject_id', label: 'Subject', type: 'select', half: true,
      options: (v) => {
        const room = options?.sections.find((s) => s.id === v.section_id)?.classroom_id
        const ids = options?.classrooms.find((c) => c.id === room)?.subject_ids ?? []
        return choices(ids.length ? options?.subjects.filter((s) => ids.includes(s.id)) : options?.subjects)
      },
    },
    { name: 'max_marks', label: 'Marks available', type: 'number', half: true },
    { name: 'pass_marks', label: 'Marks to pass', type: 'number', half: true },
  ]
  return (
    <Loaded query={query}>
      {(exam) => {
        const sections = [...new Map(exam.papers.map((p) => [p.section_id, p.section])).values()]
        return (
          <>
            <PageHead
              title={exam.name} back={{ to: '/exams', label: 'Exams and marks' }}
              lead={<>{exam.year}, {fmtRange(exam.start_date, exam.end_date)}. {exam.is_published ? 'Families can see the results.' : 'Results are not published yet.'}</>}
            >
              {admin && (
                <>
                  <Confirm
                    trigger={<Button variant="outline">Delete</Button>} title={`Delete ${exam.name}?`}
                    body="This only works while the exam has no papers, so marks are never lost." action="Delete exam" done="Exam deleted"
                    run={() => send('DELETE', `/exams/${id}`)} onDone={() => void navigate('/exams')}
                  />
                  <Button variant="outline" onClick={() => setEditing(true)}>Edit</Button>
                  <Button onClick={() => setPaper('new')}><PlusIcon /> Add paper</Button>
                </>
              )}
            </PageHead>
            {sections.length ? (
              <div className="grid gap-9">
                {sections.map((section) => (
                  <Section
                    key={section.id} title={section.label}
                    action={<Link className="text-primary underline underline-offset-4" to={`/exams/${id}/results/${section.id}`}>Results</Link>}
                  >
                    <DataTable
                      label={`Papers for ${section.label}`} rows={exam.papers.filter((p) => p.section_id === section.id)} rowKey={(p) => p.id} empty={null}
                      columns={[
                        { head: 'Subject', cell: (p) => <span className="font-medium">{p.subject}</span>, className: 'w-2/5' },
                        { head: 'Out of', right: true, cell: (p) => p.max_marks }, { head: 'To pass', right: true, cell: (p) => p.pass_marks },
                        { head: 'Entered', cell: (p) => <Tag tone={p.entered >= p.enrolled ? 'good' : 'plain'}>{p.entered} of {p.enrolled}</Tag> },
                        {
                          head: '', right: true,
                          cell: (p) => (
                            <span className="inline-flex gap-1">
                              {p.can_mark && <Button size="sm" variant="outline" asChild><Link to={`/papers/${p.id}`}>Enter marks</Link></Button>}
                              {admin && <Button size="sm" variant="ghost" onClick={() => setPaper(p)}>Edit</Button>}
                              {admin && (
                                <Confirm
                                  trigger={<Button size="sm" variant="ghost">Delete</Button>} title={`Delete the ${p.subject} paper?`}
                                  body="This only works while no marks are entered." action="Delete paper" done="Paper deleted" run={() => send('DELETE', `/papers/${p.id}`)}
                                />
                              )}
                            </span>
                          ),
                        },
                      ]}
                    />
                  </Section>
                ))}
              </div>
            ) : <Empty title="No papers yet">{admin && 'Add a paper for each class and subject being examined.'}</Empty>}
            {editing && (
              <FormDialog title="Edit exam" submit="Save changes" fields={examFields(options)} onClose={() => setEditing(false)} onSave={save.mutateAsync}
                initial={{ name: exam.name, year_id: exam.year_id, start_date: exam.start_date, end_date: exam.end_date, is_published: exam.is_published }} />
            )}
            {paper && (
              <FormDialog
                title={paper === 'new' ? 'Add a paper' : `Edit ${paper.subject}`} submit={paper === 'new' ? 'Add paper' : 'Save changes'}
                fields={paperFields} onClose={() => setPaper(null)} onSave={savePaper.mutateAsync}
                initial={paper === 'new' ? { max_marks: 100, pass_marks: 40 } : { section_id: paper.section_id, subject_id: paper.subject_id, max_marks: paper.max_marks, pass_marks: paper.pass_marks }}
              />
            )}
          </>
        )
      }}
    </Loaded>
  )
}

type MarkSheet = {
  exam: Exam; subject: string; section: SectionRef; max_marks: number; pass_marks: number
  rows: { enrollment_id: number; roll_number: number; student: StudentRef; marks: Num | null; is_absent: boolean }[]
}

export function MarksPage() {
  const id = Number(useParams().id)
  const query = useGet<MarkSheet>(`/papers/${id}/marks`)
  return <Loaded query={query} rows={10}>{(sheet) => <MarksForm id={id} sheet={sheet} />}</Loaded>
}

function MarksForm({ id, sheet }: { id: number; sheet: MarkSheet }) {
  const [edits, setEdits] = useState<Record<number, { marks?: string; is_absent?: boolean }>>({})
  const rows = sheet.rows.map((row) => ({
    ...row,
    text: edits[row.enrollment_id]?.marks ?? (row.marks === null ? '' : String(Number(row.marks))),
    is_absent: edits[row.enrollment_id]?.is_absent ?? row.is_absent,
  }))
  const save = useSend(
    () => send('PUT', `/papers/${id}/marks`, {
      rows: rows.map((r) => ({ enrollment_id: r.enrollment_id, is_absent: r.is_absent, marks: r.is_absent || r.text === '' ? null : Number(r.text) })),
    }),
    { done: 'Marks saved', onDone: () => setEdits({}) },
  )
  const wrong = (text: string) => text !== '' && !(/^\d+(\.\d{1,2})?$/.test(text) && Number(text) <= sheet.max_marks)
  const bad = rows.some((r) => !r.is_absent && wrong(r.text))
  const dirty = Object.keys(edits).length > 0
  const served = save.error instanceof ApiError ? save.error.fields : {}
  const edit = (key: number, change: { marks?: string; is_absent?: boolean }) => setEdits((old) => ({ ...old, [key]: { ...old[key], ...change } }))
  const done = rows.filter((r) => r.is_absent || r.text !== '').length
  return (
    <>
      <Unsaved when={dirty && !save.isPending} />
      <PageHead
        title={`${sheet.subject}, ${sheet.section.label}`} back={{ to: `/exams/${sheet.exam.id}`, label: sheet.exam.name }}
        lead={`Marks out of ${sheet.max_marks}, ${sheet.pass_marks} to pass. Press Enter to move down the list.`}
      />
      {rows.length ? (
        <form
          onSubmit={(event) => {
            event.preventDefault()
            if (!bad) save.mutate()
          }}
        >
          <ul className="max-w-2xl border-t-2 border-foreground">
            {rows.map((row) => {
              const error = !row.is_absent && wrong(row.text) ? `0 to ${sheet.max_marks}` : served[String(row.enrollment_id)]
              return (
                <li key={row.enrollment_id} className="grid grid-cols-[2.500rem_1fr_auto_auto] items-center gap-3 border-b">
                  <span className="flex h-full items-center justify-end border-r-2 border-destructive/50 pr-3 text-muted-foreground">{row.roll_number}</span>
                  <span className="min-w-0 py-2.5 font-medium">{row.student.name}</span>
                  <label className="flex items-center gap-2 text-sm">
                    <Checkbox checked={row.is_absent} onCheckedChange={(on) => edit(row.enrollment_id, { is_absent: Boolean(on) })} /> Absent
                  </label>
                  <span className="flex items-center gap-2">
                    {error && <span className="text-sm font-medium text-destructive">{error}</span>}
                    <Input
                      inputMode="decimal" data-mark value={row.is_absent ? '' : row.text} disabled={row.is_absent} aria-invalid={Boolean(error)}
                      aria-label={`Marks for ${row.student.name}`} className="w-20 text-right" maxLength={7}
                      onChange={(e) => edit(row.enrollment_id, { marks: e.target.value.trim() })}
                      onKeyDown={(e) => {
                        if (e.key !== 'Enter') return
                        e.preventDefault()
                        const all = [...document.querySelectorAll<HTMLInputElement>('input[data-mark]:not(:disabled)')]
                        all[all.indexOf(e.currentTarget) + 1]?.select()
                      }}
                    />
                  </span>
                </li>
              )
            })}
          </ul>
          <div className="sticky bottom-0 flex max-w-2xl items-center justify-between gap-4 bg-background py-3">
            <p className="text-muted-foreground">{done} of {rows.length} entered</p>
            <Button type="submit" disabled={!dirty || bad || save.isPending}>{save.isPending ? 'Saving…' : 'Save marks'}</Button>
          </div>
        </form>
      ) : <Empty title="No students in this class" />}
    </>
  )
}

type Results = { rows: Result[]; stats: { complete: number; passed: number; average: Num | null; subjects: { subject: string; average: Num | null }[] } }

export function ResultsPage() {
  const params = useParams()
  const id = Number(params.id)
  const section = Number(params.section)
  const navigate = useNavigate()
  const exam = useGet<Exam & { papers: Paper[] }>(`/exams/${id}`)
  const query = useGet<Results>(`/exams/${id}/results`, { section_id: section }, { keep: true })
  const sections = [...new Map((exam.data?.papers ?? []).map((p) => [p.section_id, p.section])).values()]
  const label = sections.find((s) => s.id === section)?.label ?? ''
  return (
    <>
      <PageHead title={`Results${label && ` for ${label}`}`} back={{ to: `/exams/${id}`, label: exam.data?.name ?? 'Exam' }}>
        <Pick label="Class" value={section} options={choices(sections)} onChange={(v) => void navigate(`/exams/${id}/results/${v}`)} />
        <Button variant="outline" onClick={() => void download(`/exams/${id}/results/export`, { section_id: section })}><DownloadIcon /> Export</Button>
      </PageHead>
      <Loaded query={query}>
        {({ rows, stats }) => rows.length ? (
          <div className="grid gap-9">
            <p className="text-lg">
              {stats.complete
                ? <>{stats.passed} of {stats.complete} passed, with an average of {Number(stats.average)}%.{rows.length > stats.complete && ` ${rows.length - stats.complete} still have marks missing.`}</>
                : 'No one has a full set of marks yet.'}
            </p>
            <Section title="Average by subject">
              <ul className="pt-2">
                {stats.subjects.map((s) => (
                  <li key={s.subject} className="grid grid-cols-[8rem_1fr_4rem] items-center gap-3 py-1">
                    <span>{s.subject}</span>
                    <span className="h-3 rounded-r-[4px] bg-primary" style={{ width: `${Number(s.average ?? 0)}%` }} aria-hidden />
                    <span className="text-right">{s.average === null ? 'None' : `${Number(s.average)}%`}</span>
                  </li>
                ))}
              </ul>
            </Section>
            <DataTable
              label="Results" rows={[...rows].sort((a, b) => (a.position ?? 1e9) - (b.position ?? 1e9))} rowKey={(r) => r.enrollment.id} empty={null}
              columns={[
                { head: 'Place', right: true, className: 'w-14', cell: (r) => r.position },
                { head: 'Student', cell: (r) => <StudentLink student={r.student} /> },
                ...stats.subjects.map(({ subject }) => ({
                  head: subject, right: true,
                  cell: (r: Result) => {
                    const s = r.subjects.find((x) => x.subject === subject)
                    return s && (s.marks === null ? <span className="text-muted-foreground">{s.status === 'Absent' ? 'Absent' : ''}</span>
                      : <span className={s.status === 'Fail' ? 'font-medium text-destructive' : undefined}>{Number(s.marks)}</span>)
                  },
                })),
                { head: 'Total', right: true, cell: (r) => `${Number(r.percentage)}%` },
                { head: 'Grade', cell: (r) => r.outcome === 'Incomplete' ? '' : r.grade },
                { head: 'Result', cell: (r) => <Tag tone={outcomeTone(r.outcome)}>{r.outcome}</Tag> },
                { head: '', right: true, cell: (r) => <Link className="text-primary underline underline-offset-4" to={`/exams/${id}/report/${r.student.id}`}>Report card</Link> },
              ]}
            />
          </div>
        ) : <Empty title="No results for this class" />}
      </Loaded>
    </>
  )
}

export function ReportCard() {
  const { id, student } = useParams()
  const { school_name } = useSite()
  const query = useGet<{ exam: Exam; guardian_name: string; date_of_birth: string | null; class_size: number; result: Result }>(`/exams/${id}/report-card/${student}`)
  return (
    <Loaded query={query}>
      {({ exam, result, ...more }) => (
        <div className="max-w-3xl">
          <p className="mb-6 hidden border-b-2 border-foreground pb-2 text-xl font-bold print:block">{school_name}</p>
          <PageHead title={`Report card: ${result.student.name}`} lead={`${exam.name}, ${exam.year}`}>
            <Button onClick={() => window.print()}><PrinterIcon /> Print or save as PDF</Button>
          </PageHead>
          <div className="grid gap-8">
            <Facts items={[
              ['Class', `${result.enrollment.section.label}, roll ${result.enrollment.roll_number}`],
              ['Admission no.', result.student.admission_number],
              ...(more.date_of_birth ? [['Date of birth', fmtDate(more.date_of_birth)] as [string, string]] : []),
              ...(more.guardian_name ? [['Guardian', more.guardian_name] as [string, string]] : []),
            ]} />
            <MarksTable result={result} />
            {result.outcome === 'Incomplete' ? (
              <p className="text-lg">This report is incomplete. Some marks are missing or the student was absent.</p>
            ) : (
              <Facts items={[
                ['Total', `${Number(result.total)} of ${result.max_total}`], ['Percentage', `${Number(result.percentage)}%`],
                ['Grade', `${result.grade}${result.grade_point === null ? '' : ` (${Number(result.grade_point).toFixed(2)} points)`}`],
                ['Place in class', result.position ? `${result.position} of ${more.class_size}` : ''],
                ['Result', <Tag key="o" tone={outcomeTone(result.outcome)}>{result.outcome}</Tag>],
              ]} />
            )}
            <div className="hidden grid-cols-2 gap-16 pt-20 print:grid">
              <p className="border-t border-foreground pt-1">Class teacher</p><p className="border-t border-foreground pt-1">Head of school</p>
            </div>
          </div>
        </div>
      )}
    </Loaded>
  )
}
