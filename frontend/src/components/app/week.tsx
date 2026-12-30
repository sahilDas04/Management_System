import { Empty } from '@/components/app/page'
import type { Lesson } from '@/lib/types'
import { cn } from '@/lib/utils'

export const DAYS = [
  ['MON', 'Monday'], ['TUE', 'Tuesday'], ['WED', 'Wednesday'],
  ['THU', 'Thursday'], ['FRI', 'Friday'], ['SAT', 'Saturday'],
] as const

/** A week of lessons: a grid on wide screens, a list by day on phones. */
export function Week({
  lessons, detail, onPick,
}: {
  lessons: Lesson[]
  detail: (lesson: Lesson) => string
  onPick?: (lesson: Lesson) => void
}) {
  if (!lessons.length) return <Empty title="No lessons on the timetable" />
  const days = DAYS.filter(([code]) => code !== 'SAT' || lessons.some((l) => l.day === 'SAT'))
  const slots = [...new Set(lessons.map((l) => `${l.start_time} ${l.end_time}`))].sort()
  const today = (new Date().getDay() + 6) % 7
  const block = (lesson: Lesson) => {
    const body = (
      <>
        <span className="block font-medium">{lesson.subject}</span>
        <span className="block text-sm text-muted-foreground">{detail(lesson)}</span>
      </>
    )
    return onPick ? (
      <button
        key={lesson.id} type="button" onClick={() => onPick(lesson)}
        aria-label={`Edit ${lesson.subject}, ${detail(lesson)}, ${lesson.start_time}`}
        className="block w-full rounded-md px-2 py-1.5 text-left outline-none hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        {body}
      </button>
    ) : <div key={lesson.id} className="px-2 py-1.5">{body}</div>
  }
  return (
    <>
      <div className="relative overflow-x-auto max-md:hidden print:block">
        <table className="w-full table-fixed border-collapse">
          <thead>
            <tr className="border-b-2 border-foreground text-left">
              <th className="w-24 py-2 font-medium text-muted-foreground">Time</th>
              {days.map(([code, name], i) => (
                <th key={code} className="px-2 py-2 font-bold">
                  <span className={cn(i === today && 'rounded-sm bg-highlighter px-1.5 text-highlighter-ink')}>{name}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {slots.map((slot) => {
              const [start, end] = slot.split(' ')
              return (
                <tr key={slot} className="border-b align-top">
                  <th className="border-r-2 border-destructive/50 py-2.5 text-left text-sm font-normal text-muted-foreground">
                    {start}<br />{end}
                  </th>
                  {days.map(([code]) => (
                    <td key={code} className="p-1">
                      {lessons.filter((l) => l.day === code && l.start_time === start && l.end_time === end).map(block)}
                    </td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <div className="grid gap-6 md:hidden print:hidden">
        {days.map(([code, name]) => {
          const own = lessons.filter((l) => l.day === code)
          return own.length > 0 && (
            <section key={code}>
              <h3 className="border-b-2 border-foreground pb-1 font-bold">{name}</h3>
              {own.map((l) => (
                <div key={l.id} className="flex items-center gap-3 border-b py-1">
                  <span className="w-24 shrink-0 text-sm text-muted-foreground">{l.start_time} to {l.end_time}</span>
                  <div className="grow">{block(l)}</div>
                </div>
              ))}
            </section>
          )
        })}
      </div>
    </>
  )
}
