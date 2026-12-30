/** The parts of one student's record, shared by staff pages and the family area. */
import { useState } from 'react'
import { PaperclipIcon } from 'lucide-react'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { Confirm, FormDialog } from '@/components/app/form'
import { MarkGlyph, MarkKey, statusName } from '@/components/app/marks'
import { DataTable, Empty, Loaded, Section, Tag } from '@/components/app/page'
import { Week } from '@/components/app/week'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { download, message, send, useGet, useSend, useUser } from '@/lib/api'
import { fmtDate, fmtMoment, fmtMonth, fmtShort, plural, toDate, useMoney, useToday } from '@/lib/format'
import type {
  Exam, Fee, Homework, Lesson, Loan, Num, Result, Status, Summary, Totals, Year,
} from '@/lib/types'

export function AttendanceRecord({ id }: { id: number }) {
  const query = useGet<{
    year: Year | null
    summary: Summary
    records: { date: string; status: Status; remarks: string }[]
  }>(`/students/${id}/attendance`)
  return (
    <Loaded query={query}>
      {({ year, summary, records }) => {
        if (!year || !records.length) return <Empty title="No attendance recorded yet" />
        const byDate = new Map(records.map((r) => [r.date, r]))
        const months = [...new Set(records.map((r) => r.date.slice(0, 7)))]
        const exceptions = records.filter((r) => r.status !== 'PRESENT')
        return (
          <div className="grid gap-8">
            <p className="text-lg">
              <strong>{summary.percentage}%</strong> attendance in {year.name}. Here on{' '}
              {plural(summary.present + summary.late, 'day')} of {summary.total}, late {summary.late},
              on leave {summary.leave}, absent {summary.absent}.
            </p>
            <div className="relative overflow-x-auto">
              <div className="min-w-max">
                {months.map((month) => {
                  const [y, m] = month.split('-').map(Number)
                  const days = new Date(y, m, 0).getDate()
                  return (
                    <div key={month} className="flex items-center border-b border-ruling/70">
                      <span className="w-36 shrink-0 self-stretch border-r-2 border-destructive/50 py-2">{fmtMonth(month)}</span>
                      {Array.from({ length: days }, (_, i) => {
                        const date = `${month}-${String(i + 1).padStart(2, '0')}`
                        const record = byDate.get(date)
                        const weekend = [0, 6].includes(toDate(date).getDay())
                        return (
                          <span
                            key={date} className="flex h-9 w-5 items-center justify-center"
                            title={record ? `${fmtDate(date)}: ${statusName(record.status)}` : undefined}
                          >
                            {record ? <MarkGlyph status={record.status} /> : weekend ? null : <MarkGlyph status={null} />}
                          </span>
                        )
                      })}
                    </div>
                  )
                })}
              </div>
            </div>
            <MarkKey />
            {exceptions.length > 0 && (
              <Section title="Days absent, late or on leave">
                <DataTable
                  label="Days absent, late or on leave" rows={exceptions} rowKey={(r) => r.date} empty={null}
                  columns={[
                    { head: 'Date', cell: (r) => fmtDate(r.date) },
                    { head: 'Status', cell: (r) => <Tag tone={r.status === 'ABSENT' ? 'bad' : 'plain'}>{statusName(r.status)}</Tag> },
                    { head: 'Remark', cell: (r) => r.remarks, className: 'whitespace-normal' },
                  ]}
                />
              </Section>
            )}
          </div>
        )
      }}
    </Loaded>
  )
}

export const outcomeTone = (outcome: string) =>
  outcome === 'Pass' ? 'good' : outcome === 'Fail' ? 'bad' : 'plain'

export function ResultsRecord({ id }: { id: number }) {
  const query = useGet<(Result & { exam: Exam })[]>(`/students/${id}/results`)
  return (
    <Loaded query={query}>
      {(rows) => rows.length ? (
        <div className="grid gap-9">
          {rows.map((row) => (
            <Section
              key={row.exam.id} title={`${row.exam.name}, ${row.exam.year}`}
              action={
                <Link to={`/exams/${row.exam.id}/report/${id}`} className="text-primary underline underline-offset-4">
                  Report card
                </Link>
              }
            >
              <p className="py-2 text-lg">
                {row.outcome === 'Incomplete' ? 'Some marks are still missing.' : (
                  <><strong>{Number(row.percentage)}%</strong>, grade {row.grade}. <Tag tone={outcomeTone(row.outcome)}>{row.outcome}</Tag></>
                )}
              </p>
              <MarksTable result={row} />
            </Section>
          ))}
        </div>
      ) : <Empty title="No results yet">Results appear here once an exam is published.</Empty>}
    </Loaded>
  )
}

export function MarksTable({ result }: { result: Result }) {
  return (
    <DataTable
      label="Marks by subject" rows={result.subjects} rowKey={(s) => s.exam_subject_id} empty={null}
      columns={[
        { head: 'Subject', cell: (s) => <span className="font-medium">{s.subject}</span> },
        { head: 'Marks', right: true, cell: (s) => s.marks === null ? '' : Number(s.marks) },
        { head: 'Out of', right: true, cell: (s) => s.max_marks },
        { head: 'To pass', right: true, cell: (s) => s.pass_marks },
        { head: 'Result', cell: (s) => <Tag tone={outcomeTone(s.status)}>{s.status}</Tag> },
      ]}
    />
  )
}

export const feeTone = (status: Fee['status']) =>
  status === 'PAID' ? 'good' : status === 'OVERDUE' ? 'bad' : 'plain'
export const feeLabel = { PAID: 'Paid', PARTIAL: 'Part paid', PENDING: 'To pay', OVERDUE: 'Overdue' }

export function FeesRecord({ id }: { id: number }) {
  const money = useMoney()
  const staff = useUser().role === 'ADMIN'
  const query = useGet<{ items: Fee[]; totals: Totals }>(`/students/${id}/fees`)
  return (
    <Loaded query={query}>
      {({ items, totals }) => items.length ? (
        <div className="grid gap-8">
          <p className="text-lg">
            {Number(totals.balance) > 0
              ? <><strong>{money(totals.balance)}</strong> to pay, out of {money(totals.due)} billed.</>
              : `Everything is paid: ${money(totals.paid)}.`}
          </p>
          <DataTable
            label="Fees" rows={items} rowKey={(f) => f.id} empty={null}
            columns={[
              { head: 'Fee', cell: (f) => staff ? <Link to={`/fees/${f.id}`} className="font-medium hover:underline">{f.fee_type}</Link> : <span className="font-medium">{f.fee_type}</span> },
              { head: 'Year', cell: (f) => f.year, className: 'max-sm:hidden' },
              { head: 'Due', cell: (f) => fmtDate(f.due_date) },
              { head: 'Amount', right: true, cell: (f) => money(f.amount_due) },
              { head: 'Left to pay', right: true, cell: (f) => money(f.balance) },
              { head: 'Status', cell: (f) => <Tag tone={feeTone(f.status)}>{feeLabel[f.status]}</Tag> },
            ]}
          />
          {items.some((f) => f.payments?.length) && (
            <Section title="Payments">
              <DataTable
                label="Payments" rowKey={(p) => p.id} empty={null}
                rows={items.flatMap((f) => (f.payments ?? []).map((p) => ({ ...p, fee: f.fee_type })))
                  .sort((a, b) => b.payment_date.localeCompare(a.payment_date))}
                columns={[
                  { head: 'Date', cell: (p) => fmtDate(p.payment_date) },
                  { head: 'For', cell: (p) => p.fee },
                  { head: 'Amount', right: true, cell: (p) => money(p.amount) },
                  { head: 'Receipt', cell: (p) => <Link to={`/receipts/${p.id}`} className="text-primary underline underline-offset-4">{p.receipt_number}</Link> },
                ]}
              />
            </Section>
          )}
        </div>
      ) : <Empty title="No fees billed" />}
    </Loaded>
  )
}

function HandIn({ homework, onClose }: { homework: Homework; onClose: () => void }) {
  const old = homework.submission
  const [answer, setAnswer] = useState(old?.answer ?? '')
  const [file, setFile] = useState<File | null>(null)
  const [keep, setKeep] = useState(Boolean(old?.file))
  const hand = useSend(
    () => {
      const form = new FormData()
      form.set('answer', answer)
      form.set('keep_file', String(keep && !file))
      if (file) form.set('file', file)
      return send('PUT', `/homework/${homework.id}/submission`, form)
    },
    { done: 'Handed in', quiet: true, onDone: onClose },
  )
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="pr-8 text-lg font-bold">{homework.title}</DialogTitle>
          <DialogDescription>{homework.subject}, due {fmtDate(homework.due_date)}</DialogDescription>
        </DialogHeader>
        <form
          className="grid gap-4"
          onSubmit={(event) => {
            event.preventDefault()
            if (file && file.size > 5 * 1024 * 1024) return toast.error('The file must be 5 MB or smaller.')
            hand.mutate()
          }}
        >
          {homework.instructions && <p className="whitespace-pre-wrap">{homework.instructions}</p>}
          {hand.error && <p role="alert" className="border-l-4 border-destructive pl-3 font-medium">{message(hand.error)}</p>}
          <div className="grid gap-1.5">
            <Label htmlFor="answer">Your answer</Label>
            <Textarea id="answer" rows={7} maxLength={20000} value={answer} onChange={(e) => setAnswer(e.target.value)} />
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="file">File <span className="font-normal text-muted-foreground">(optional)</span></Label>
            {keep && old?.file && !file && (
              <p className="flex items-center gap-2">
                <PaperclipIcon className="size-4" /> {old.file.name}
                <Button type="button" variant="link" size="sm" onClick={() => setKeep(false)}>Remove</Button>
              </p>
            )}
            <Input id="file" type="file" accept=".pdf,.docx,.jpg,.jpeg,.png" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            <p className="text-sm text-muted-foreground">PDF, Word, JPG or PNG, up to 5 MB.</p>
          </div>
          <Button type="submit" disabled={hand.isPending} className="justify-self-end">
            {hand.isPending ? 'Sending…' : 'Hand in'}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function HomeworkRecord({ id }: { id: number }) {
  const user = useUser()
  const today = useToday()
  const [open, setOpen] = useState<Homework | null>(null)
  const query = useGet<Homework[]>(`/students/${id}/homework`)
  return (
    <Loaded query={query}>
      {(rows) => (
        <>
          {rows.length ? (
            <ul>
              {rows.map((h) => {
                const s = h.submission
                const late = !s && h.due_date < today
                return (
                  <li key={h.id} className="grid gap-1 border-b py-3 sm:grid-cols-[1fr_auto] sm:gap-6">
                    <div className="min-w-0">
                      <p><span className="font-medium">{h.title}</span> <span className="text-muted-foreground">{h.subject}</span></p>
                      {h.instructions && <p className="max-w-prose whitespace-pre-wrap text-muted-foreground">{h.instructions}</p>}
                      {s?.feedback && <p className="mt-1 max-w-prose border-l-4 border-highlighter pl-3">{s.feedback}</p>}
                      {s?.file && (
                        <Button variant="link" size="sm" className="px-0" onClick={() => void download(`/homework/submissions/${s.id}/file`)}>
                          <PaperclipIcon /> {s.file.name}
                        </Button>
                      )}
                    </div>
                    <div className="flex items-start gap-4 sm:justify-end sm:text-right">
                      <div>
                        <p>Due {fmtShort(h.due_date)}</p>
                        {s?.reviewed_at ? (
                          <Tag tone="good">{s.marks !== null ? `${Number(s.marks)} of ${h.max_marks}` : 'Reviewed'}</Tag>
                        ) : s ? (
                          <Tag tone="plain">Handed in{s.late ? ' late' : ''}</Tag>
                        ) : (
                          <Tag tone={late ? 'bad' : 'plain'}>{late ? 'Missing' : 'Not handed in'}</Tag>
                        )}
                      </div>
                      {user.role === 'STUDENT' && !s?.reviewed_at && (
                        <Button variant={s ? 'outline' : 'default'} size="sm" onClick={() => setOpen(h)}>
                          {s ? 'Change' : 'Hand in'}
                        </Button>
                      )}
                    </div>
                  </li>
                )
              })}
            </ul>
          ) : <Empty title="No homework set" />}
          {open && <HandIn homework={open} onClose={() => setOpen(null)} />}
        </>
      )}
    </Loaded>
  )
}

type Note = { id: number; kind: 'MERIT' | 'CONCERN'; note: string; date: string; author: string | null; can_delete: boolean }

export function NotesRecord({ id }: { id: number }) {
  const user = useUser()
  const today = useToday()
  const [adding, setAdding] = useState(false)
  const staff = user.role === 'ADMIN' || user.role === 'TEACHER'
  const query = useGet<Note[]>(`/students/${id}/behaviour`)
  const add = useSend((body: unknown) => send('POST', `/students/${id}/behaviour`, body), {
    done: 'Note added', quiet: true, onDone: () => setAdding(false),
  })
  return (
    <>
      {staff && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <p className="text-muted-foreground">The student and their parents can read these.</p>
          <Button variant="outline" onClick={() => setAdding(true)}>Add a note</Button>
        </div>
      )}
      <Loaded query={query}>
        {(notes) => notes.length ? (
          <ul>
            {notes.map((n) => (
              <li key={n.id} className="flex items-start justify-between gap-4 border-b py-3">
                <div>
                  <Tag tone={n.kind === 'MERIT' ? 'good' : 'bad'}>{n.kind === 'MERIT' ? 'Merit' : 'Concern'}</Tag>
                  <p className="max-w-prose">{n.note}</p>
                  <p className="text-sm text-muted-foreground">{fmtDate(n.date)}{n.author && `, ${n.author}`}</p>
                </div>
                {n.can_delete && (
                  <Confirm
                    trigger={<Button variant="ghost" size="sm">Delete</Button>}
                    title="Delete this note?" body="It will disappear from the student's record."
                    action="Delete note" done="Note deleted" run={() => send('DELETE', `/behaviour/${n.id}`)}
                  />
                )}
              </li>
            ))}
          </ul>
        ) : <Empty title="No notes" />}
      </Loaded>
      {adding && (
        <FormDialog
          title="Add a conduct note" submit="Add note" onClose={() => setAdding(false)}
          initial={{ kind: 'MERIT', date: today, note: '' }} onSave={add.mutateAsync}
          fields={[
            { name: 'kind', label: 'Kind', type: 'select', half: true, options: [{ value: 'MERIT', label: 'Merit' }, { value: 'CONCERN', label: 'Concern' }] },
            { name: 'date', label: 'Date', type: 'date', half: true },
            { name: 'note', label: 'Note', type: 'textarea', max: 500 },
          ]}
        />
      )}
    </>
  )
}

export function LibraryRecord({ id }: { id: number }) {
  const query = useGet<Loan[]>(`/students/${id}/loans`)
  return (
    <Loaded query={query}>
      {(loans) => (
        <DataTable
          label="Borrowed books" rows={loans} rowKey={(l) => l.id} empty={<Empty title="No books borrowed" />}
          columns={[
            { head: 'Book', cell: (l) => <span className="font-medium">{l.book}</span> },
            { head: 'Borrowed', cell: (l) => fmtDate(l.issued_on) },
            { head: 'Due back', cell: (l) => fmtDate(l.due_on) },
            { head: 'Status', cell: (l) => l.returned_on
              ? <Tag tone="plain">Returned {fmtShort(l.returned_on)}</Tag>
              : l.overdue ? <Tag tone="bad">Overdue</Tag> : 'On loan' },
          ]}
        />
      )}
    </Loaded>
  )
}

export function TimetableRecord({ id }: { id: number }) {
  const query = useGet<Lesson[]>(`/students/${id}/timetable`)
  return <Loaded query={query}>{(lessons) => <Week lessons={lessons} detail={(l) => l.teacher} />}</Loaded>
}

export const lastSeen = (when: string | null) => (when ? fmtMoment(when) : 'Never signed in')
export const amount = (value: Num) => Number(value)
