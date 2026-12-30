import { StrictMode, lazy, type ComponentType, type ReactElement } from 'react'
import { QueryClientProvider } from '@tanstack/react-query'
import { createRoot } from 'react-dom/client'
import { Navigate, createBrowserRouter, type RouteObject } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import './index.css'
import { Layout } from '@/components/app/layout'
import { Toaster } from '@/components/ui/sonner'
import { TooltipProvider } from '@/components/ui/tooltip'
import { queryClient, useUser } from '@/lib/api'
import type { Role } from '@/lib/types'
import { Forgot, Login, NewPassword, Reset } from '@/pages/auth'
import { Broken, NotFound } from '@/pages/errors'

/** Loads a page's code the first time someone opens it. */
const page = <M,>(load: () => Promise<M>, name: keyof M) =>
  lazy(async () => ({ default: (await load())[name] as ComponentType }))

const people = () => import('@/pages/people')
const homework = () => import('@/pages/homework')
const exams = () => import('@/pages/exams')
const fees = () => import('@/pages/fees')
const schedule = () => import('@/pages/schedule')
const office = () => import('@/pages/office')

const STAFF: Role[] = ['ADMIN', 'TEACHER']
const ADMIN: Role[] = ['ADMIN']
const FAMILY: Role[] = ['STUDENT', 'PARENT']

/** Keeps people on pages meant for them. The server checks every request regardless. */
function For({ roles, children }: { roles?: Role[]; children: ReactElement }) {
  const user = useUser()
  return !roles || roles.includes(user.role) ? children : <Navigate to="/" replace />
}

const route = (path: string, Page: ComponentType, roles?: Role[]): RouteObject => ({
  path, element: <For roles={roles}><Page /></For>, errorElement: <Broken />,
})

const router = createBrowserRouter([
  { path: '/login', element: <Login />, errorElement: <Broken /> },
  { path: '/forgot-password', element: <Forgot />, errorElement: <Broken /> },
  { path: '/reset-password', element: <Reset />, errorElement: <Broken /> },
  { path: '/new-password', element: <NewPassword />, errorElement: <Broken /> },
  {
    path: '/', element: <Layout />, errorElement: <Broken />,
    children: [
      { index: true, ...route('', page(() => import('@/pages/today'), 'default')), path: undefined } as RouteObject,
      route('students', page(people, 'Students'), STAFF),
      route('students/:id', page(people, 'Student'), STAFF),
      route('attention', page(people, 'Attention'), STAFF),
      route('teachers', page(people, 'Teachers'), ADMIN),
      route('teachers/:id', page(people, 'TeacherPage'), ADMIN),
      route('accounts', page(people, 'Accounts'), ADMIN),
      route('register', page(() => import('@/pages/register'), 'default'), STAFF),
      route('leave', page(() => import('@/pages/leave'), 'default')),
      route('homework', page(homework, 'HomeworkList'), STAFF),
      route('homework/:id', page(homework, 'HomeworkPage'), STAFF),
      route('exams', page(exams, 'Exams'), STAFF),
      route('exams/:id', page(exams, 'ExamPage'), STAFF),
      route('exams/:id/results/:section', page(exams, 'ResultsPage'), STAFF),
      route('exams/:id/report/:student', page(exams, 'ReportCard')),
      route('papers/:id', page(exams, 'MarksPage'), STAFF),
      route('timetable', page(schedule, 'Timetable'), STAFF),
      route('calendar', page(schedule, 'Calendar')),
      route('notices', page(schedule, 'Notices')),
      route('notices/:id', page(schedule, 'NoticePage')),
      route('library', page(office, 'Library')),
      route('fees', page(fees, 'Fees'), ADMIN),
      route('fees/:id', page(fees, 'FeePage'), ADMIN),
      route('receipts/:id', page(fees, 'Receipt'), [...ADMIN, ...FAMILY]),
      route('setup', page(office, 'Setup'), ADMIN),
      route('history', page(office, 'History'), ADMIN),
      route('account', page(office, 'AccountPage')),
      route('my/:part', page(() => import('@/pages/my'), 'default'), FAMILY),
      route('*', NotFound),
    ],
  },
])

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <TooltipProvider delayDuration={100}>
        <RouterProvider router={router} />
        <Toaster position="bottom-right" />
      </TooltipProvider>
    </QueryClientProvider>
  </StrictMode>,
)
