import { useState } from 'react'
import { PaperclipIcon, PlusIcon } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router'
import { Confirm, FormDialog, Pick, choices, type Field, type Values } from '@/components/app/form'
import { DataTable, Empty, Loaded, PageHead, Pager, StudentLink, Tag, useFilters } from '@/components/app/page'
import { Button } from '@/components/ui/button'
import { download, send, useGet, useOptions, useSend, useUser } from '@/lib/api'
import { addDays, fmtDate, fmtMoment, plural, useToday } from '@/lib/format'
import type { Homework, Options, Paged, StudentRef, Submission } from '@/lib/types'

const DETAILS: Field[] = [
  { name: 'title', label: 'Title', max: 200 },
  { name: 'instructions', label: 'Instructions', type: 'textarea', optional: true, max: 10000 },
  { name: 'due_date', label: 'Due', type: 'date', half: true },
  { name: 'max_marks', label: 'Marked out of', type: 'number', half: true, optional: true, hint: 'Leave empty for feedback only.' },
]

function placeFields(options: Options, admin: boolean, year: number): Field[] {
  const mine = options.teaching.filter((t) => t.year_id === year)
  return [
    {
      name: 'section_id', label: 'Class', type: 'select', half: true, clears: ['subject_id'],
      options: choices(admin ? options.sections : options.sections.filter((s) => mine.some((t) => t.section_id === s.id))),
    },
    {
      name: 'subject_id', label: 'Subject', type: 'select', half: true,
      options: (v) => {
        if (!admin) return choices(options.subjects.filter((s) => mine.some((t) => t.section_id === v.section_id && t.subject_id === s.id)))
        const room = options.sections.find((s) => s.id === v.section_id)?.classroom_id
        const ids = options.classrooms.find((c) => c.id === room)?.subject_ids ?? []
        return choices(ids.length ? options.subjects.filter((s) => ids.includes(s.id)) : options.subjects)
      },
    },
  ]
}

export function HomeworkList() {
  const admin = useUser().role === 'ADMIN'
  const today = useToday()
  const filters = useFilters()
  const options = useOptions().data
  const [adding, setAdding] = useState(false)
  const year = options?.years.find((y) => y.is_current)
  const query = useGet<Paged<Homework>>(
    '/homework', { section_id: filters.get('section'), when: filters.get('when'), page: filters.page }, { keep: true },
  )
  const add = useSend((body: Values) => send('POST', '/homework', { ...body, year_id: year!.id }), {
    done: 'Homework set', quiet: true, onDone: () => setAdding(false),
  })
  return (
    <>
      <PageHead title="Homework"><Button disabled={!year} onClick={() => setAdding(true)}><PlusIcon /> Set homework</Button></PageHead>
      <div className="mb-4 flex flex-wrap gap-2">
        <Pick label="Class" none="Every class" value={filters.get('section')} options={choices(options?.sections)} onChange={(v) => filters.set({ section: String(v ?? '') })} />
        <Pick
          label="When" none="Any due date" value={filters.get('when')} onChange={(v) => filters.set({ when: String(v ?? '') })}
          options={[{ value: 'open', label: 'Still open' }, { value: 'past', label: 'Past due' }]}
        />
      </div>
      <Loaded query={query}>
        {(data) => (
          <>
            <DataTable
              label="Homework" rows={data.items} rowKey={(h) => h.id} empty={<Empty title="No homework here">Set some and it appears for the class straight away.</Empty>}
              columns={[
                { head: 'Title', cell: (h) => <Link to={`/homework/${h.id}`} className="font-medium hover:underline">{h.title}</Link>, className: 'whitespace-normal min-w-48' },
                { head: 'Class', cell: (h) => h.section.label }, { head: 'Subject', cell: (h) => h.subject },
                { head: 'Due', cell: (h) => fmtDate(h.due_date) }, { head: 'Handed in', right: true, cell: (h) => h.submitted },
                { head: 'To review', cell: (h) => h.to_review ? <Tag tone="wait">{h.to_review}</Tag> : <span className="text-muted-foreground">None</span> },
              ]}
            />
            <Pager data={data} noun={['piece', 'pieces']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
      {adding && options && year && (
        <FormDialog
          title="Set homework" submit="Set homework" fields={[...placeFields(options, admin, year.id), ...DETAILS]}
          initial={{ due_date: addDays(today, 7) }} onClose={() => setAdding(false)} onSave={add.mutateAsync}
        />
      )}
    </>
  )
}

type Detail = Homework & { students: { student: StudentRef; roll_number: number; submission: Submission | null }[] }

export function HomeworkPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const [editing, setEditing] = useState(false)
  const [open, setOpen] = useState<Detail['students'][number] | null>(null)
  const query = useGet<Detail>(`/homework/${id}`)
  const save = useSend((body: Values) => send('PUT', `/homework/${id}`, body), { done: 'Changes saved', quiet: true, onDone: () => setEditing(false) })
  const review = useSend((body: Values) => send('PUT', `/homework/submissions/${open!.submission!.id}/review`, body), {
    done: 'Review saved', quiet: true, onDone: () => setOpen(null),
  })
  return (
    <Loaded query={query}>
      {(h) => {
        const handed = h.students.filter((s) => s.submission).length
        return (
          <>
            <PageHead
              title={h.title} back={{ to: '/homework', label: 'Homework' }}
              lead={`${h.subject}, ${h.section.label}. Due ${fmtDate(h.due_date)}. ${handed} of ${h.students.length} handed in.`}
            >
              <Button variant="outline" onClick={() => setEditing(true)}>Edit</Button>
              <Confirm
                trigger={<Button variant="outline">Delete</Button>} title="Delete this homework?"
                body={handed ? `${plural(handed, 'hand-in')} and any marks go with it. This cannot be undone.` : 'It disappears for the class.'}
                action="Delete homework" done="Homework deleted" run={() => send('DELETE', `/homework/${id}`)} onDone={() => void navigate('/homework')}
              />
            </PageHead>
            {h.instructions && <p className="mb-6 max-w-prose whitespace-pre-wrap">{h.instructions}</p>}
            <DataTable
              label="Hand-ins" rows={h.students} rowKey={(s) => s.student.id} empty={<Empty title="No students in this class" />}
              columns={[
                { head: 'Roll', cell: (s) => s.roll_number, className: 'w-14' },
                { head: 'Student', cell: (s) => <StudentLink student={s.student} /> },
                { head: 'Handed in', cell: (s) => s.submission ? <>{fmtMoment(s.submission.submitted_at)} {s.submission.late && <Tag tone="bad">Late</Tag>}</> : <span className="text-muted-foreground">Not yet</span> },
                { head: 'Result', cell: (s) => s.submission?.reviewed_at ? <Tag tone="good">{s.submission.marks === null ? 'Reviewed' : `${Number(s.submission.marks)} of ${h.max_marks}`}</Tag> : s.submission ? <Tag tone="wait">To review</Tag> : null },
                { head: '', right: true, cell: (s) => s.submission && <Button variant="outline" size="sm" onClick={() => setOpen(s)}>{s.submission.reviewed_at ? 'Open' : 'Review'}</Button> },
              ]}
            />
            {editing && (
              <FormDialog
                title="Edit homework" submit="Save changes" fields={DETAILS} onClose={() => setEditing(false)}
                initial={{ title: h.title, instructions: h.instructions, due_date: h.due_date, max_marks: h.max_marks }}
                onSave={(body) => save.mutateAsync({ ...body, year_id: h.year_id, section_id: h.section_id, subject_id: h.subject_id })}
              />
            )}
            {open?.submission && (
              <FormDialog
                wide title={open.student.name} submit="Save review" onClose={() => setOpen(null)} onSave={review.mutateAsync}
                description={
                  <span className="block text-foreground">
                    <span className="block max-h-72 overflow-y-auto border-l-2 border-ruling pl-3 whitespace-pre-wrap">
                      {open.submission.answer || 'No written answer.'}
                    </span>
                    {open.submission.file && (
                      <Button variant="link" className="mt-2 px-0" onClick={() => void download(`/homework/submissions/${open.submission!.id}/file`)}>
                        <PaperclipIcon /> {open.submission.file.name}
                      </Button>
                    )}
                  </span>
                }
                initial={{ marks: open.submission.marks, feedback: open.submission.feedback }}
                fields={[
                  { name: 'marks', label: `Marks out of ${h.max_marks}`, type: 'number', half: true, optional: true, show: () => h.max_marks !== null },
                  { name: 'feedback', label: 'Feedback', type: 'textarea', optional: true, max: 2000, hint: 'Saving locks the answer, so the student can no longer change it.' },
                ]}
              />
            )}
          </>
        )
      }}
    </Loaded>
  )
}
