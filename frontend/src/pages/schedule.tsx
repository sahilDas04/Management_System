import { useState } from 'react'
import { ChevronLeftIcon, ChevronRightIcon, PlusIcon, PrinterIcon } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router'
import { Confirm, FormDialog, Pick, choices, type Field, type Values } from '@/components/app/form'
import { DataTable, Empty, Loaded, PageHead, Pager, Tag, useFilters } from '@/components/app/page'
import { DAYS, Week } from '@/components/app/week'
import { Button } from '@/components/ui/button'
import { send, useGet, useOptions, useSend, useUser } from '@/lib/api'
import { addDays, fmtDate, fmtMonth, fmtRange, sentence, toDate, toIso, useToday } from '@/lib/format'
import type { CalendarItem, Lesson, Notice, Paged } from '@/lib/types'
import { cn } from '@/lib/utils'

// ------------------------------------------------------------------ timetable

function MyWeek() {
  const query = useGet<Lesson[]>('/timetable/mine')
  return (
    <>
      <PageHead title="Your timetable"><Button variant="outline" onClick={() => window.print()}><PrinterIcon /> Print</Button></PageHead>
      <Loaded query={query}>{(lessons) => <Week lessons={lessons} detail={(l) => l.section.label} />}</Loaded>
    </>
  )
}

function EditTimetable() {
  const filters = useFilters()
  const options = useOptions()
  const [open, setOpen] = useState<Lesson | 'new' | null>(null)
  const o = options.data
  const year = Number(filters.get('year')) || o?.years.find((y) => y.is_current)?.id || o?.years[0]?.id
  const section = Number(filters.get('section')) || o?.sections[0]?.id
  const query = useGet<Lesson[]>(year && section ? '/timetable/section' : null, { year_id: year, section_id: section }, { keep: true })
  const save = useSend(
    (body: Values) => {
      const full = { ...body, year_id: year, section_id: section }
      return open === 'new' ? send('POST', '/timetable', full) : send('PUT', `/timetable/${(open as Lesson).id}`, full)
    },
    { done: 'Timetable saved', quiet: true, onDone: () => setOpen(null) },
  )
  const drop = useSend((id: number) => send('DELETE', `/timetable/${id}`), { done: 'Lesson removed', onDone: () => setOpen(null) })
  const room = o?.sections.find((s) => s.id === section)?.classroom_id
  const taught = o?.classrooms.find((c) => c.id === room)?.subject_ids ?? []
  const fields: Field[] = [
    { name: 'day', label: 'Day', type: 'select', options: DAYS.map(([value, label]) => ({ value, label })) },
    { name: 'start_time', label: 'Starts', type: 'time', half: true }, { name: 'end_time', label: 'Ends', type: 'time', half: true },
    { name: 'subject_id', label: 'Subject', type: 'select', half: true, options: choices(taught.length ? o?.subjects.filter((s) => taught.includes(s.id)) : o?.subjects) },
    { name: 'teacher_id', label: 'Teacher', type: 'select', half: true, options: choices(o?.teachers) },
  ]
  return (
    <>
      <PageHead title="Timetable" lead="Choose a lesson to change it. Clashes for a class or a teacher are refused.">
        <Button variant="outline" onClick={() => window.print()}><PrinterIcon /> Print</Button>
        <Button disabled={!section || !year} onClick={() => setOpen('new')}><PlusIcon /> Add lesson</Button>
      </PageHead>
      <div className="mb-5 flex flex-wrap gap-2">
        <Pick label="Class" value={section} options={choices(o?.sections)} onChange={(v) => filters.set({ section: String(v) })} />
        <Pick label="Year" value={year} options={choices(o?.years)} onChange={(v) => filters.set({ year: String(v) })} />
      </div>
      {o && !(year && section) ? <Empty title="Add a school year and a class first" /> : (
        <Loaded query={query}>{(lessons) => <Week lessons={lessons} detail={(l) => l.teacher} onPick={setOpen} />}</Loaded>
      )}
      {open && (
        <FormDialog
          title={open === 'new' ? 'Add a lesson' : `Edit ${open.subject}`} submit={open === 'new' ? 'Add lesson' : 'Save changes'}
          fields={fields} onClose={() => setOpen(null)} onSave={save.mutateAsync}
          description={open === 'new' ? undefined : (
            <Button variant="link" className="h-auto p-0 text-destructive" disabled={drop.isPending} onClick={() => drop.mutate(open.id)}>Remove this lesson</Button>
          )}
          initial={open === 'new' ? { day: 'MON', start_time: '09:00', end_time: '09:45' } : { ...Object.fromEntries(fields.map((f) => [f.name, open[f.name as keyof Lesson]])) }}
        />
      )}
    </>
  )
}

export const Timetable = () => useUser().role === 'ADMIN' ? <EditTimetable /> : <MyWeek />

// ------------------------------------------------------------------ calendar

const KIND = { HOLIDAY: 'Holiday', EVENT: 'Event', MEETING: 'Meeting', EXAM: 'Exam' }
const EVENT: Field[] = [
  { name: 'title', label: 'Title', max: 150 },
  { name: 'kind', label: 'Kind', type: 'select', options: ['HOLIDAY', 'EVENT', 'MEETING'].map((v) => ({ value: v, label: sentence(v) })) },
  { name: 'start_date', label: 'First day', type: 'date', half: true }, { name: 'end_date', label: 'Last day', type: 'date', half: true },
  { name: 'description', label: 'Details', type: 'textarea', optional: true, max: 2000 },
]

export function Calendar() {
  const admin = useUser().role === 'ADMIN'
  const today = useToday()
  const filters = useFilters()
  const [open, setOpen] = useState<CalendarItem | 'new' | null>(null)
  const month = /^\d{4}-(0[1-9]|1[0-2])$/.test(filters.get('month')) ? filters.get('month') : today.slice(0, 7)
  const first = `${month}-01`
  const start = addDays(first, -((toDate(first).getDay() + 6) % 7))
  const days = Array.from({ length: 42 }, (_, i) => addDays(start, i)).filter((d, i) => i < 35 || d.slice(0, 7) === month || addDays(start, 35).slice(0, 7) === month)
  const query = useGet<CalendarItem[]>('/calendar', { start, end: days.at(-1) }, { keep: true })
  const move = (count: number) => {
    const date = toDate(first)
    date.setMonth(date.getMonth() + count)
    filters.set({ month: toIso(date).slice(0, 7) })
  }
  const save = useSend((body: Values) => open === 'new' ? send('POST', '/events', body) : send('PUT', `/events/${(open as CalendarItem).id}`, body), {
    done: 'Calendar saved', quiet: true, onDone: () => setOpen(null),
  })
  const drop = useSend((id: number) => send('DELETE', `/events/${id}`), { done: 'Removed from the calendar', onDone: () => setOpen(null) })
  const editable = (item: CalendarItem) => admin && item.kind !== 'EXAM'
  return (
    <>
      <PageHead title={fmtMonth(first)}>
        <Button variant="outline" size="icon" aria-label="Month before" onClick={() => move(-1)}><ChevronLeftIcon /></Button>
        <Button variant="outline" onClick={() => filters.set({ month: '' })}>This month</Button>
        <Button variant="outline" size="icon" aria-label="Month after" onClick={() => move(1)}><ChevronRightIcon /></Button>
        {admin && <Button onClick={() => setOpen('new')}><PlusIcon /> Add to calendar</Button>}
      </PageHead>
      <Loaded query={query}>
        {(items) => {
          const inMonth = items.filter((i) => i.start_date.slice(0, 7) <= month && i.end_date.slice(0, 7) >= month)
          return (
            <div className="grid gap-9">
              <div className="grid grid-cols-7 border-t-2 border-foreground max-md:hidden">
                {DAYS.map(([, name]) => name).concat('Sunday' as never).map((name) => <p key={name} className="px-2 py-1.5 text-sm font-medium">{name}</p>)}
                {days.map((date) => {
                  const own = items.filter((i) => i.start_date <= date && i.end_date >= date)
                  return (
                    <div key={date} className={cn('min-h-24 border-t border-ruling/70 p-1.5 not-nth-[7n+1]:border-l', date.slice(0, 7) !== month && 'bg-muted text-muted-foreground', own.some((i) => i.kind === 'HOLIDAY') && 'bg-destructive/7')}>
                      <span className={cn('inline-block px-1 text-sm', date === today && 'rounded-sm bg-highlighter font-bold text-highlighter-ink')}>{Number(date.slice(8))}</span>
                      {own.map((i) => editable(i) ? (
                        <button key={`${i.kind}${i.id}`} type="button" onClick={() => setOpen(i)} className="block w-full rounded-sm px-1 text-left text-sm leading-snug font-medium hover:underline focus-visible:ring-3">{i.title}</button>
                      ) : <p key={`${i.kind}${i.id}`} className="px-1 text-sm leading-snug font-medium">{i.title}</p>)}
                    </div>
                  )
                })}
              </div>
              <DataTable
                label="Dates this month" rows={inMonth} rowKey={(i) => `${i.kind}${i.id}`} empty={<Empty title="Nothing on this month" />}
                columns={[
                  { head: 'Date', cell: (i) => fmtRange(i.start_date, i.end_date) },
                  { head: 'What', className: 'whitespace-normal', cell: (i) => <><span className="font-medium">{i.title}</span>{i.description && <span className="block max-w-prose text-muted-foreground">{i.description}</span>}</> },
                  { head: 'Kind', cell: (i) => <Tag tone={i.kind === 'HOLIDAY' ? 'bad' : 'plain'}>{KIND[i.kind]}</Tag> },
                  ...(admin ? [{ head: '', right: true, cell: (i: CalendarItem) => editable(i) && <Button size="sm" variant="outline" onClick={() => setOpen(i)}>Edit</Button> }] : []),
                ]}
              />
            </div>
          )
        }}
      </Loaded>
      {open && (
        <FormDialog
          title={open === 'new' ? 'Add to the calendar' : `Edit ${open.title}`} submit={open === 'new' ? 'Add' : 'Save changes'} fields={EVENT}
          onClose={() => setOpen(null)} onSave={save.mutateAsync}
          description={open === 'new' ? undefined : <Button variant="link" className="h-auto p-0 text-destructive" disabled={drop.isPending} onClick={() => drop.mutate(open.id)}>Remove from the calendar</Button>}
          initial={open === 'new' ? { kind: 'EVENT', start_date: today, end_date: today } : Object.fromEntries(EVENT.map((f) => [f.name, open[f.name as keyof CalendarItem]]))}
        />
      )}
    </>
  )
}

// ------------------------------------------------------------------ notices

const AUDIENCE = { ALL: 'Everyone', TEACHERS: 'Teachers', STUDENTS: 'Students and parents', CLASS: 'One class' }

function NoticeForm({ notice, onClose }: { notice: Notice | null; onClose: () => void }) {
  const today = useToday()
  const options = useOptions().data
  const save = useSend((body: Values) => notice ? send('PUT', `/notices/${notice.id}`, body) : send('POST', '/notices', body), {
    done: (_, body) => (body.is_published ? 'Notice published' : 'Draft saved'), quiet: true, onDone: onClose,
  })
  const fields: Field[] = [
    { name: 'title', label: 'Title', max: 200 }, { name: 'description', label: 'Notice', type: 'textarea', max: 10000 },
    { name: 'audience', label: 'Who it is for', type: 'select', half: true, options: Object.entries(AUDIENCE).map(([value, label]) => ({ value, label })) },
    { name: 'classroom_id', label: 'Class', type: 'select', half: true, options: choices(options?.classrooms), show: (v) => v.audience === 'CLASS' },
    { name: 'publish_date', label: 'Show from', type: 'date', half: true }, { name: 'expiry_date', label: 'Take down after', type: 'date', half: true, optional: true },
    { name: 'is_published', label: 'Publish', type: 'switch', hint: 'Leave off to keep it as a draft only you can see.' },
  ]
  return (
    <FormDialog
      wide title={notice ? 'Edit notice' : 'Write a notice'} submit="Save notice" fields={fields} onClose={onClose} onSave={save.mutateAsync}
      initial={notice ? Object.fromEntries(fields.map((f) => [f.name, notice[f.name as keyof Notice]])) : { audience: 'ALL', publish_date: today, is_published: true }}
    />
  )
}

function NoticeState({ notice }: { notice: Notice }) {
  const today = useToday()
  if (!notice.is_published) return <Tag tone="wait">Draft</Tag>
  if (notice.publish_date > today) return <Tag tone="plain">From {fmtDate(notice.publish_date)}</Tag>
  if (notice.expiry_date && notice.expiry_date < today) return <Tag tone="plain">Taken down</Tag>
  return null
}

export function Notices() {
  const user = useUser()
  const filters = useFilters()
  const [writing, setWriting] = useState(false)
  const query = useGet<Paged<Notice>>('/notices', { page: filters.page }, { keep: true })
  return (
    <>
      <PageHead title="Notices">{user.can_publish_notices && <Button onClick={() => setWriting(true)}><PlusIcon /> Write a notice</Button>}</PageHead>
      <Loaded query={query}>
        {(data) => (
          <>
            {data.items.length ? (
              <ul className="border-t">
                {data.items.map((n) => (
                  <li key={n.id} className="border-b py-4">
                    <div className="flex items-baseline justify-between gap-4">
                      <h2 className="text-lg font-bold"><Link to={`/notices/${n.id}`} className="hover:underline">{n.title}</Link></h2>
                      <NoticeState notice={n} />
                    </div>
                    <p className="line-clamp-2 max-w-prose">{n.description}</p>
                    <p className="mt-1 text-sm text-muted-foreground">
                      {fmtDate(n.publish_date)}{n.author && `, ${n.author}`}. For {n.audience === 'CLASS' ? n.classroom : AUDIENCE[n.audience].toLowerCase()}.
                    </p>
                  </li>
                ))}
              </ul>
            ) : <Empty title="Nothing on the board" />}
            <Pager data={data} noun={['notice', 'notices']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
      {writing && <NoticeForm notice={null} onClose={() => setWriting(false)} />}
    </>
  )
}

export function NoticePage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const [editing, setEditing] = useState(false)
  const query = useGet<Notice>(`/notices/${id}`)
  return (
    <Loaded query={query}>
      {(n) => (
        <article>
          <PageHead
            title={n.title} back={{ to: '/notices', label: 'Notices' }}
            lead={<>{fmtDate(n.publish_date)}{n.author && `, ${n.author}`}. For {n.audience === 'CLASS' ? n.classroom : AUDIENCE[n.audience].toLowerCase()}. <NoticeState notice={n} /></>}
          >
            {n.can_edit && (
              <>
                <Confirm
                  trigger={<Button variant="outline">Delete</Button>} title="Delete this notice?" body="To keep a record, edit it and turn off Publish instead."
                  action="Delete notice" done="Notice deleted" run={() => send('DELETE', `/notices/${id}`)} onDone={() => void navigate('/notices')}
                />
                <Button onClick={() => setEditing(true)}>Edit</Button>
              </>
            )}
          </PageHead>
          <p className="max-w-prose text-lg leading-relaxed break-words whitespace-pre-wrap">{n.description}</p>
          {editing && <NoticeForm notice={n} onClose={() => setEditing(false)} />}
        </article>
      )}
    </Loaded>
  )
}
