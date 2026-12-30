import { useEffect, useState } from 'react'
import { ChevronLeftIcon, ChevronRightIcon, DownloadIcon } from 'lucide-react'
import { Pick, choices } from '@/components/app/form'
import { MarkGlyph, MarkKey, statusName } from '@/components/app/marks'
import { Empty, Loaded, PageHead, StudentLink, Tag, useFilters } from '@/components/app/page'
import { Unsaved } from '@/components/app/unsaved'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { download, send, useGet, useOptions, useSend } from '@/lib/api'
import { addDays, fmtLong, plural, useToday } from '@/lib/format'
import type { Status, StudentRef, Summary } from '@/lib/types'
import { cn } from '@/lib/utils'

const STATUSES: Status[] = ['PRESENT', 'LATE', 'LEAVE', 'ABSENT']
type Row = {
  enrollment_id: number
  roll_number: number
  student: StudentRef
  status: Status | null
  remarks: string
  approved_leave: boolean
}
type Sheet = { date: string; marked: boolean; holiday: string | null; rows: Row[] }

function Daily({ year, section, date }: { year: number; section: number; date: string }) {
  const query = useGet<Sheet>('/attendance/register', { year_id: year, section_id: section, date })
  return <Loaded query={query} rows={10}>{(sheet) => <DailySheet {...{ sheet, year, section, date }} />}</Loaded>
}

function DailySheet({ sheet, year, section, date }: { sheet: Sheet; year: number; section: number; date: string }) {
  // Only what has been touched, laid over the saved sheet, so a refresh never wipes it.
  const [edits, setEdits] = useState<Record<number, { status?: Status; remarks?: string }>>({})
  const rows = sheet.rows.map((row) => ({
    ...row,
    status: edits[row.enrollment_id]?.status ?? row.status ?? (row.approved_leave ? ('LEAVE' as const) : null),
    remarks: edits[row.enrollment_id]?.remarks ?? row.remarks,
  }))
  const dirty = Object.keys(edits).length > 0
  const left = rows.filter((row) => !row.status).length
  const save = useSend(
    () => send('PUT', '/attendance/register', {
      year_id: year, section_id: section, date,
      rows: rows.map(({ enrollment_id, status, remarks }) => ({ enrollment_id, status, remarks })),
    }),
    { done: 'Register saved', onDone: () => setEdits({}) },
  )
  const edit = (id: number, change: { status?: Status; remarks?: string }) =>
    setEdits((old) => ({ ...old, [id]: { ...old[id], ...change } }))
  if (!rows.length) return <Empty title="No students in this class">Enrol students for this year first.</Empty>
  return (
    <>
      <Unsaved when={dirty && !save.isPending} />
      {sheet.holiday && <p className="mb-4 border-l-4 border-highlighter pl-3">The calendar has a holiday on this day: {sheet.holiday}.</p>}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <p className="text-muted-foreground">
          {fmtLong(date)}. {sheet.marked ? 'Already taken; changes are kept in the history.' : 'Not taken yet.'}
        </p>
        <Button
          variant="outline" disabled={!left}
          onClick={() => rows.filter((r) => !r.status).forEach((r) => edit(r.enrollment_id, { status: 'PRESENT' }))}
        >
          Mark the rest present
        </Button>
      </div>
      <ul className="border-t-2 border-foreground">
        {rows.map((row) => (
          <li key={row.enrollment_id} className="grid grid-cols-[2.500rem_1fr] items-center gap-x-3 border-b md:grid-cols-[2.500rem_minmax(10rem,1fr)_auto_minmax(8rem,14rem)]">
            <span className="flex h-full items-center justify-end border-r-2 border-destructive/50 pr-3 text-muted-foreground max-md:row-span-2">
              {row.roll_number}
            </span>
            <span className="py-2">
              <StudentLink student={row.student} />
              {row.approved_leave && <span className="ml-2 text-sm"><Tag tone="wait">Leave approved</Tag></span>}
            </span>
            <fieldset className="flex gap-1 py-1.5 max-md:col-start-2">
              <legend className="sr-only">Attendance for {row.student.name}</legend>
              {STATUSES.map((status) => (
                <label
                  key={status}
                  className={cn(
                    'flex h-9 cursor-pointer items-center gap-1.5 rounded-md border border-transparent px-2 text-sm text-muted-foreground hover:bg-muted has-focus-visible:ring-3 has-focus-visible:ring-ring/50',
                    row.status === status && 'border-foreground bg-accent font-medium text-foreground',
                  )}
                >
                  <input
                    type="radio" className="sr-only" name={`s${row.enrollment_id}`} checked={row.status === status}
                    onChange={() => edit(row.enrollment_id, { status })}
                  />
                  <MarkGlyph status={status} />
                  <span className="max-sm:sr-only">{statusName(status)}</span>
                </label>
              ))}
            </fieldset>
            <Input
              value={row.remarks} maxLength={200} placeholder="Remark" aria-label={`Remark for ${row.student.name}`}
              className="border-transparent hover:border-input max-md:hidden"
              onChange={(e) => edit(row.enrollment_id, { remarks: e.target.value })}
            />
          </li>
        ))}
      </ul>
      <MarkKey className="mt-3 sm:hidden" />
      <div className="sticky bottom-0 mt-4 flex items-center justify-between gap-4 border-t bg-background py-3">
        <p aria-live="polite" className="text-muted-foreground">
          {left ? `${plural(left, 'student')} still to mark` : `${rows.filter((r) => r.status === 'PRESENT' || r.status === 'LATE').length} of ${rows.length} here`}
        </p>
        <Button disabled={left > 0 || save.isPending || (!dirty && sheet.marked)} onClick={() => save.mutate()}>
          {save.isPending ? 'Saving…' : 'Save register'}
        </Button>
      </div>
    </>
  )
}

type Month = {
  month: string
  days: number
  first_weekday: number
  holidays: Record<string, string>
  rows: { enrollment_id: number; roll_number: number; student: StudentRef; days: Record<string, Status>; summary: Summary }[]
}

function Monthly({ year, section, month }: { year: number; section: number; month: string }) {
  const query = useGet<Month>('/attendance/month', { year_id: year, section_id: section, month }, { keep: true })
  return (
    <Loaded query={query} rows={10}>
      {(data) => data.rows.length ? (
        <>
          <div className="relative overflow-x-auto">
            <table className="w-max min-w-full border-collapse">
              <thead>
                <tr className="border-b-2 border-foreground text-sm">
                  <th className="sticky left-0 z-10 min-w-44 border-r-2 border-destructive/50 bg-background py-2 text-left">Student</th>
                  {Array.from({ length: data.days }, (_, i) => {
                    const weekend = (data.first_weekday + i) % 7 > 4
                    const holiday = data.holidays[String(i + 1)]
                    return (
                      <th key={i} title={holiday} className={cn('w-6 font-normal text-muted-foreground', (weekend || holiday) && 'bg-muted')}>
                        {i + 1}
                      </th>
                    )
                  })}
                  <th className="pl-3 text-right">Here</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => (
                  <tr key={row.enrollment_id} className="border-b border-ruling/70">
                    <th className="sticky left-0 z-10 border-r-2 border-destructive/50 bg-background py-1 pr-3 text-left font-normal whitespace-nowrap">
                      <span className="mr-2 inline-block w-5 text-right text-sm text-muted-foreground">{row.roll_number}</span>
                      <StudentLink student={row.student} />
                    </th>
                    {Array.from({ length: data.days }, (_, i) => {
                      const status = row.days[String(i + 1)]
                      const off = (data.first_weekday + i) % 7 > 4 || data.holidays[String(i + 1)]
                      return (
                        <td key={i} className={cn('p-0', off && 'bg-muted')}>
                          {status && (
                            <span className="flex justify-center" title={statusName(status)}>
                              <MarkGlyph status={status} /><span className="sr-only">{statusName(status)}</span>
                            </span>
                          )}
                        </td>
                      )
                    })}
                    <td className={cn('pl-3 text-right font-medium', (row.summary.percentage ?? 100) < 75 && 'text-destructive')}>
                      {row.summary.percentage === null ? '' : `${row.summary.percentage}%`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <MarkKey className="mt-3" />
        </>
      ) : <Empty title="No students in this class" />}
    </Loaded>
  )
}

export default function Register() {
  const today = useToday()
  const filters = useFilters()
  const options = useOptions()
  const data = options.data
  const year = Number(filters.get('year')) || data?.years.find((y) => y.is_current)?.id || data?.years[0]?.id
  const section = Number(filters.get('section')) || data?.sections[0]?.id
  const date = /^\d{4}-\d\d-\d\d$/.test(filters.get('date')) ? filters.get('date') : today
  const month = /^\d{4}-\d\d$/.test(filters.get('month')) ? filters.get('month') : date.slice(0, 7)
  const monthly = filters.get('view') === 'month'
  const [typed, setTyped] = useState(date)
  useEffect(() => setTyped(date), [date])
  return (
    <>
      <PageHead title="Register">
        {monthly && year && section && (
          <Button variant="outline" onClick={() => void download('/attendance/month/export', { year_id: year, section_id: section, month })}>
            <DownloadIcon /> Export month
          </Button>
        )}
      </PageHead>
      <Loaded query={options}>
        {(o) => !year || !section ? (
          <Empty title="No classes to show">You need a school year, a class and students before taking a register.</Empty>
        ) : (
          <>
            <div className="mb-6 flex flex-wrap items-center gap-2">
              <Tabs value={monthly ? 'month' : 'day'} onValueChange={(v) => filters.set({ view: v === 'month' ? v : '' })}>
                <TabsList className="h-9!"><TabsTrigger value="day" className="px-3">Day</TabsTrigger><TabsTrigger value="month" className="px-3">Month</TabsTrigger></TabsList>
              </Tabs>
              <Pick label="Class" value={section} options={choices(o.sections)} onChange={(v) => filters.set({ section: String(v) })} />
              {o.years.length > 1 && <Pick label="Year" value={year} options={choices(o.years)} onChange={(v) => filters.set({ year: String(v) })} />}
              {monthly ? (
                <Input type="month" aria-label="Month" className="w-44" value={month} max={today.slice(0, 7)} onChange={(e) => e.target.value && filters.set({ month: e.target.value })} />
              ) : (
                <div className="flex gap-1">
                  <Button variant="outline" size="icon" aria-label="Day before" onClick={() => filters.set({ date: addDays(date, -1) })}><ChevronLeftIcon /></Button>
                  <Input
                    type="date" aria-label="Date" className="w-40" value={typed} max={today}
                    onChange={(e) => {
                      setTyped(e.target.value)
                      if (e.target.value > '1900' && e.target.value <= today) filters.set({ date: e.target.value })
                    }}
                  />
                  <Button variant="outline" size="icon" aria-label="Day after" disabled={date >= today} onClick={() => filters.set({ date: addDays(date, 1) })}><ChevronRightIcon /></Button>
                </div>
              )}
            </div>
            {monthly
              ? <Monthly {...{ year, section, month }} />
              : <Daily key={`${year}-${section}-${date}`} {...{ year, section, date }} />}
          </>
        )}
      </Loaded>
    </>
  )
}
