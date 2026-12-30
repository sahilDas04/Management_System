import type { Status } from '@/lib/types'
import { cn } from '@/lib/utils'

type Mark = Status | null
const NAMES: Record<Status, string> = {
  PRESENT: 'Present', LATE: 'Late', LEAVE: 'On leave', ABSENT: 'Absent',
}

/** One register mark. Each status has its own shape, so colour is never the only cue. */
export function MarkGlyph({ status, className }: { status: Mark; className?: string }) {
  return (
    <svg viewBox="0 0 10 20" className={cn('h-5 w-2.5 shrink-0', className)} aria-hidden="true">
      {status === 'PRESENT' && (
        <path d="M6.500 2.500 3.500 17.500" className="stroke-primary" strokeWidth="2.200" strokeLinecap="round" />
      )}
      {status === 'LATE' && (
        <>
          <path d="M5 10 3.500 17.500" className="stroke-primary" strokeWidth="2.200" strokeLinecap="round" />
          <circle cx="6.200" cy="4.500" r="1.500" className="fill-primary" />
        </>
      )}
      {status === 'LEAVE' && (
        <circle cx="5" cy="10" r="3.300" className="stroke-muted-foreground" fill="none" strokeWidth="1.600" />
      )}
      {status === 'ABSENT' && (
        <path d="M1.500 6 8.500 14M8.500 6 1.500 14" className="stroke-destructive" strokeWidth="2.200" strokeLinecap="round" />
      )}
      {status === null && <circle cx="5" cy="15.500" r="1.100" className="fill-ruling" />}
    </svg>
  )
}

/** A class as a row of marks, one per student. */
export function MarkRow({
  counts, unmarked = 0,
}: {
  counts: { present: number; late: number; leave: number; absent: number }
  unmarked?: number
}) {
  const marks: Mark[] = [
    ...Array<Mark>(counts.present).fill('PRESENT'),
    ...Array<Mark>(counts.late).fill('LATE'),
    ...Array<Mark>(counts.leave).fill('LEAVE'),
    ...Array<Mark>(counts.absent).fill('ABSENT'),
    ...Array<Mark>(unmarked).fill(null),
  ]
  const label = `${counts.present} present, ${counts.late} late, ${counts.leave} on leave, ${counts.absent} absent, ${unmarked} not marked`
  return (
    <span role="img" aria-label={label} className="flex flex-wrap items-center gap-x-0.5">
      {marks.map((status, index) => (
        <MarkGlyph key={index} status={status} />
      ))}
    </span>
  )
}

export function MarkKey({ className }: { className?: string }) {
  return (
    <ul className={cn('flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground', className)}>
      {(Object.keys(NAMES) as Status[]).map((status) => (
        <li key={status} className="flex items-center gap-1.5">
          <MarkGlyph status={status} />
          {NAMES[status]}
        </li>
      ))}
    </ul>
  )
}

export const statusName = (status: Status) => NAMES[status]
