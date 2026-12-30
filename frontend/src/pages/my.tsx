import type { ComponentType } from 'react'
import { useParams } from 'react-router'
import { Empty, PageHead } from '@/components/app/page'
import {
  AttendanceRecord, FeesRecord, HomeworkRecord, LibraryRecord, NotesRecord, ResultsRecord, TimetableRecord,
} from '@/components/app/record'
import { useUser } from '@/lib/api'
import { useChild } from '@/lib/child'
import { NotFound } from '@/pages/errors'

const PARTS: Record<string, [string, ComponentType<{ id: number }>]> = {
  attendance: ['Attendance', AttendanceRecord], homework: ['Homework', HomeworkRecord], results: ['Results', ResultsRecord],
  timetable: ['Timetable', TimetableRecord], notes: ['Conduct notes', NotesRecord], fees: ['Fees', FeesRecord], library: ['Borrowed books', LibraryRecord],
}

/** One part of a student's own record, or of the child a parent has chosen. */
export default function My() {
  const user = useUser()
  const { child } = useChild()
  const part = PARTS[useParams().part ?? '']
  if (!part) return <NotFound />
  const [title, Part] = part
  return (
    <>
      <PageHead title={title} lead={user.role === 'PARENT' && child ? child.name : undefined} />
      {child ? <Part key={child.id} id={child.id} /> : <Empty title="No student is linked to this account">Ask the school office to link one.</Empty>}
    </>
  )
}
