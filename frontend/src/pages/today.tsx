import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Bars } from '@/components/app/bars'
import { MarkKey, MarkRow } from '@/components/app/marks'
import { Empty, Loaded, PageHead, Section, StudentLink, Tag } from '@/components/app/page'
import { useGet, useUser } from '@/lib/api'
import { fmtDate, fmtLong, fmtRange, fmtShort, plural, sentence, toDate, useMoney } from '@/lib/format'
import type {
  CalendarItem, Child, Lesson, Notice, Num, Risk, SectionRef, Summary, Year,
} from '@/lib/types'

type ChildToday = Child & {
  attendance?: Summary
  homework?: { id: number; title: string; subject: string; due_date: string }[]
  fees_owed?: Num
  lessons?: Lesson[]
}
type Data = {
  today: string
  year: Year | null
  holiday: string | null
  notices: Notice[]
  events: CalendarItem[]
  register?: { section: SectionRef; marked: boolean; students: number; summary: Summary }[]
  trend?: { date: string; percentage: number | null; total: number }[]
  pending_leave?: number
  at_risk?: { total: number; top: Risk[] }
  counts?: { students: number; teachers: number; classes: number }
  fees?: {
    billed: Num; collected: Num; outstanding: Num; overdue_count: number; overdue_amount: Num
    months: { month: string; amount: Num }[]
  }
  lessons?: Lesson[]
  to_review?: number
  students?: ChildToday[]
}

const line = 'underline decoration-ruling decoration-2 underline-offset-4 hover:decoration-foreground'

function Register({ data }: { data: Data }) {
  const rows = data.register ?? []
  if (!rows.length)
    return <Empty title="No classes yet">Students appear here once they are enrolled for the current year.</Empty>
  return (
    <>
      <ul>
        {rows.map((row) => (
          <li key={row.section.id} className="grid grid-cols-[6.500rem_1fr] items-center gap-x-4 border-b py-2 sm:grid-cols-[6.500rem_1fr_9rem]">
            <Link
              to={`/register?section=${row.section.id}&date=${data.today}`}
              className="border-r-2 border-destructive/50 py-1 font-medium hover:underline"
            >
              {row.section.label}
            </Link>
            <MarkRow counts={row.summary} unmarked={row.students - row.summary.total} />
            <span className="text-sm text-muted-foreground max-sm:col-start-2 sm:text-right">
              {row.marked
                ? `${row.summary.present + row.summary.late} of ${row.students} here`
                : data.holiday ? 'Holiday' : <Tag tone="wait">Not taken yet</Tag>}
            </span>
          </li>
        ))}
      </ul>
      <MarkKey className="mt-3" />
    </>
  )
}

function Lessons({ lessons, showSection }: { lessons: Lesson[]; showSection?: boolean }) {
  if (!lessons.length) return <Empty title="No lessons today" />
  return (
    <ol>
      {lessons.map((lesson) => (
        <li key={lesson.id} className="flex gap-4 border-b py-2">
          <span className="w-24 shrink-0 text-muted-foreground">{lesson.start_time} to {lesson.end_time}</span>
          <span className="font-medium">{lesson.subject}</span>
          <span className="ml-auto text-right text-muted-foreground">
            {showSection ? lesson.section.label : lesson.teacher}
          </span>
        </li>
      ))}
    </ol>
  )
}

function Notices({ notices }: { notices: Notice[] }) {
  return (
    <Section title="Notices" action={<Link to="/notices" className={line}>All notices</Link>}>
      {notices.length ? (
        <ul>
          {notices.map((notice) => (
            <li key={notice.id} className="border-b py-2.5">
              <Link to={`/notices/${notice.id}`} className="font-medium hover:underline">{notice.title}</Link>
              <p className="text-sm text-muted-foreground">{fmtDate(notice.publish_date)}</p>
            </li>
          ))}
        </ul>
      ) : <Empty title="Nothing on the board" />}
    </Section>
  )
}

function Events({ events }: { events: CalendarItem[] }) {
  return (
    <Section title="Coming up" action={<Link to="/calendar" className={line}>Calendar</Link>}>
      {events.length ? (
        <ul>
          {events.map((event) => (
            <li key={event.id} className="flex justify-between gap-4 border-b py-2.5">
              <span>
                <span className="font-medium">{event.title}</span>
                <span className="block text-sm text-muted-foreground">{sentence(event.kind)}</span>
              </span>
              <span className="text-right text-sm text-muted-foreground">{fmtRange(event.start_date, event.end_date)}</span>
            </li>
          ))}
        </ul>
      ) : <Empty title="No dates ahead" />}
    </Section>
  )
}

function Trend({ data }: { data: Data }) {
  const trend = data.trend ?? []
  if (trend.length < 2) return null
  const letters = new Intl.DateTimeFormat('en-GB', { weekday: 'narrow' })
  return (
    <Section title="Attendance over the last two weeks">
      <Bars
        label="Percentage of students attending each day" max={100}
        bars={trend.map((d) => ({
          key: d.date, label: letters.format(toDate(d.date)), value: d.percentage ?? 0,
          text: `${d.percentage ?? 0}% of ${d.total}`, title: fmtShort(d.date),
        }))}
      />
    </Section>
  )
}

function Attention({ data }: { data: Data }) {
  const risk = data.at_risk
  return (
    <Section
      title="Needs attention"
      action={risk?.total ? <Link to="/attention" className={line}>See all {risk.total}</Link> : null}
    >
      {risk?.top.length ? (
        <ul>
          {risk.top.map((item) => (
            <li key={item.student.id} className="border-b py-2.5">
              <div className="flex justify-between gap-3">
                <StudentLink student={item.student} />
                <span className="text-sm text-muted-foreground">{item.section.label}</span>
              </div>
              <p className="text-sm text-muted-foreground">{item.reasons.map((r) => r.text).join('. ')}.</p>
            </li>
          ))}
        </ul>
      ) : <Empty title="No one is flagged">Students appear here when attendance, marks or homework slip.</Empty>}
    </Section>
  )
}

/** The day in one sentence, with each fact linking to where you deal with it. */
function Brief({ data }: { data: Data }) {
  const money = useMoney()
  const parts: ReactNode[] = []
  const rows = data.register ?? []
  const taken = rows.filter((row) => row.marked).length
  if (data.holiday) parts.push(<>It is a holiday: {data.holiday}.</>)
  else if (rows.length)
    parts.push(<><Link className={line} to="/register">{taken} of {plural(rows.length, 'register')}</Link> taken.</>)
  if (data.to_review)
    parts.push(<><Link className={line} to="/homework">{plural(data.to_review, 'piece')} of homework</Link> to review.</>)
  if (data.pending_leave)
    parts.push(<><Link className={line} to="/leave">{plural(data.pending_leave, 'leave request')}</Link> waiting for an answer.</>)
  if (data.fees?.overdue_count)
    parts.push(
      <><Link className={line} to="/fees?status=OVERDUE">{plural(data.fees.overdue_count, 'fee')} overdue</Link>, {money(data.fees.overdue_amount)} in all.</>,
    )
  return <p className="text-lg text-foreground">{parts.map((part, i) => <span key={i}>{part} </span>)}</p>
}

function StaffToday({ data }: { data: Data }) {
  const money = useMoney()
  const months = data.fees?.months ?? []
  const name = new Intl.DateTimeFormat('en-GB', { month: 'short' })
  return (
    <div className="grid gap-x-12 gap-y-9 lg:grid-cols-[3fr_2fr]">
      <div className="grid content-start gap-9">
        {data.lessons && <Section title="Your lessons"><Lessons lessons={data.lessons} showSection /></Section>}
        <Section title="Register"><Register data={data} /></Section>
        <Trend data={data} />
        {data.fees && (
          <Section title="Fees received" action={<Link to="/fees" className={line}>All fees</Link>}>
            <p className="mb-4 pt-1 text-muted-foreground">
              {money(data.fees.collected)} of {money(data.fees.billed)} billed has come in.
              {' '}{money(data.fees.outstanding)} is still to pay.
            </p>
            <Bars
              label="Money received each month" max={Math.max(...months.map((m) => Number(m.amount)))}
              bars={months.map((m) => ({
                key: m.month, label: name.format(toDate(m.month)), value: Number(m.amount),
                text: money(m.amount), title: name.format(toDate(m.month)),
              }))}
            />
          </Section>
        )}
      </div>
      <div className="grid content-start gap-9">
        <Attention data={data} />
        <Notices notices={data.notices} />
        <Events events={data.events} />
      </div>
    </div>
  )
}

function ChildBlock({ child }: { child: ChildToday }) {
  const money = useMoney()
  if (!child.enrollment)
    return <Section title={child.name}><Empty title="Not enrolled in a class yet">The school office can add this.</Empty></Section>
  const owed = Number(child.fees_owed ?? 0)
  return (
    <div className="grid gap-6">
      <Section title={`${child.name}, ${child.enrollment.section.label}`}>
        <p className="border-b py-3 text-lg">
          {child.attendance?.total
            ? <>Attended {child.attendance.present + child.attendance.late} of {plural(child.attendance.total, 'day')} this year ({child.attendance.percentage}%). </>
            : 'No attendance recorded yet. '}
          {owed > 0 ? <>{money(owed)} in fees to pay.</> : 'No fees to pay.'}
        </p>
        <h3 className="mt-5 mb-1 font-medium">Lessons today</h3>
        <Lessons lessons={child.lessons ?? []} />
        <h3 className="mt-5 mb-1 font-medium">Homework to hand in</h3>
        {child.homework?.length ? (
          <ul>
            {child.homework.map((h) => (
              <li key={h.id} className="flex justify-between gap-4 border-b py-2">
                <span><span className="font-medium">{h.title}</span> <span className="text-muted-foreground">{h.subject}</span></span>
                <span className="text-muted-foreground">Due {fmtShort(h.due_date)}</span>
              </li>
            ))}
          </ul>
        ) : <Empty title="All handed in" />}
      </Section>
    </div>
  )
}

export default function Today() {
  const user = useUser()
  const query = useGet<Data>('/dashboard')
  return (
    <Loaded query={query}>
      {(data) => (
        <>
          <PageHead
            title={fmtLong(data.today)}
            lead={user.role === 'ADMIN' || user.role === 'TEACHER'
              ? <Brief data={data} />
              : data.holiday && `Holiday: ${data.holiday}`}
          />
          {!data.year && user.role === 'ADMIN' && (
            <Empty title="Start by setting up the school year">
              Add the current academic year, classes and subjects in{' '}
              <Link to="/setup" className={line}>Classes and setup</Link>.
            </Empty>
          )}
          {data.students ? (
            <div className="grid gap-x-12 gap-y-9 lg:grid-cols-[3fr_2fr]">
              <div className="grid content-start gap-9">
                {data.students.length
                  ? data.students.map((child) => <ChildBlock key={child.id} child={child} />)
                  : <Empty title="No students are linked to this account">Ask the school office to link your child.</Empty>}
              </div>
              <div className="grid content-start gap-9">
                <Notices notices={data.notices} />
                <Events events={data.events} />
              </div>
            </div>
          ) : <StaffToday data={data} />}
        </>
      )}
    </Loaded>
  )
}
