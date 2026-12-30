import { Suspense, useEffect, useState } from 'react'
import {
  BookOpenIcon, CalendarDaysIcon, CalendarOffIcon, ClipboardCheckIcon, Clock3Icon, EyeIcon,
  FileTextIcon, GraduationCapIcon, HistoryIcon, HouseIcon, KeyRoundIcon, LibraryIcon, LogOutIcon,
  MegaphoneIcon, MenuIcon, MoonIcon, NotebookPenIcon, SearchIcon, SettingsIcon, SunIcon, UserIcon,
  UsersIcon, WalletIcon, type LucideIcon,
} from 'lucide-react'
import { Link, NavLink, Navigate, Outlet, ScrollRestoration, useLocation, useNavigate } from 'react-router'
import { Pick } from '@/components/app/form'
import { Failed } from '@/components/app/page'
import { Button } from '@/components/ui/button'
import {
  Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList,
} from '@/components/ui/command'
import { Dialog, DialogContent, DialogTitle } from '@/components/ui/dialog'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { Skeleton } from '@/components/ui/skeleton'
import { queryClient, send, useGet, useMe, useSend, useSite, useUser } from '@/lib/api'
import { useChild } from '@/lib/child'
import { setTheme, useTheme } from '@/lib/theme'
import type { Role } from '@/lib/types'
import { cn } from '@/lib/utils'

type Item = { to: string; label: string; icon: LucideIcon; roles: Role[] }
type Group = { title?: string; items: Item[] }
const STAFF: Role[] = ['ADMIN', 'TEACHER']
const FAMILY: Role[] = ['STUDENT', 'PARENT']
const ALL: Role[] = [...STAFF, ...FAMILY]
const NAV: Group[] = [
  { items: [{ to: '/', label: 'Today', icon: HouseIcon, roles: ALL }] },
  {
    title: 'School record',
    items: [
      { to: '/my/attendance', label: 'Attendance', icon: ClipboardCheckIcon, roles: FAMILY },
      { to: '/my/homework', label: 'Homework', icon: NotebookPenIcon, roles: FAMILY },
      { to: '/my/results', label: 'Results', icon: FileTextIcon, roles: FAMILY },
      { to: '/my/timetable', label: 'Timetable', icon: Clock3Icon, roles: FAMILY },
      { to: '/my/notes', label: 'Conduct notes', icon: EyeIcon, roles: FAMILY },
      { to: '/my/fees', label: 'Fees', icon: WalletIcon, roles: FAMILY },
      { to: '/my/library', label: 'Borrowed books', icon: BookOpenIcon, roles: FAMILY },
      { to: '/leave', label: 'Leave requests', icon: CalendarOffIcon, roles: FAMILY },
    ],
  },
  {
    title: 'People',
    items: [
      { to: '/students', label: 'Students', icon: GraduationCapIcon, roles: STAFF },
      { to: '/attention', label: 'Needs attention', icon: EyeIcon, roles: STAFF },
      { to: '/teachers', label: 'Teachers', icon: UsersIcon, roles: ['ADMIN'] },
      { to: '/accounts', label: 'Sign-in accounts', icon: KeyRoundIcon, roles: ['ADMIN'] },
    ],
  },
  {
    title: 'Teaching',
    items: [
      { to: '/register', label: 'Register', icon: ClipboardCheckIcon, roles: STAFF },
      { to: '/leave', label: 'Leave requests', icon: CalendarOffIcon, roles: STAFF },
      { to: '/homework', label: 'Homework', icon: NotebookPenIcon, roles: STAFF },
      { to: '/exams', label: 'Exams and marks', icon: FileTextIcon, roles: STAFF },
      { to: '/timetable', label: 'Timetable', icon: Clock3Icon, roles: STAFF },
    ],
  },
  {
    title: 'School',
    items: [
      { to: '/notices', label: 'Notices', icon: MegaphoneIcon, roles: ALL },
      { to: '/calendar', label: 'Calendar', icon: CalendarDaysIcon, roles: ALL },
      { to: '/library', label: 'Library', icon: LibraryIcon, roles: ALL },
      { to: '/fees', label: 'Fees', icon: WalletIcon, roles: ['ADMIN'] },
      { to: '/setup', label: 'Classes and setup', icon: SettingsIcon, roles: ['ADMIN'] },
      { to: '/history', label: 'Change history', icon: HistoryIcon, roles: ['ADMIN'] },
    ],
  },
]

const navFor = (role: Role) =>
  NAV.map((group) => ({ ...group, items: group.items.filter((item) => item.roles.includes(role)) }))
    .filter((group) => group.items.length)

function Navigation({ onGo }: { onGo?: () => void }) {
  const user = useUser()
  const { school_name } = useSite()
  const { child, choose } = useChild()
  return (
    <div className="flex h-full flex-col overflow-y-auto px-3 py-5">
      <Link to="/" onClick={onGo} className="mb-5 flex items-center gap-2.5 px-2 leading-tight font-bold">
        <img src="/favicon.svg" alt="" className="size-8" />
        {school_name}
      </Link>
      {user.students.length > 1 && (
        <Pick
          label="Child" value={child?.id} className="mb-4 w-full"
          options={user.students.map((s) => ({ value: s.id, label: s.name }))}
          onChange={(id) => choose(Number(id))}
        />
      )}
      <nav aria-label="Main" className="grid gap-4">
        {navFor(user.role).map((group, i) => (
          <div key={group.title ?? i}>
            {group.title && <p className="mb-1 px-2 text-sm text-muted-foreground">{group.title}</p>}
            <ul>
              {group.items.map(({ to, label, icon: Icon }) => (
                <li key={to}>
                  <NavLink
                    to={to} end={to === '/'} onClick={onGo}
                    className={({ isActive }) => cn(
                      'flex h-9 items-center gap-2.5 rounded-md px-2 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 lg:h-8',
                      isActive
                        ? 'bg-highlighter font-bold text-highlighter-ink'
                        : 'hover:bg-foreground/7',
                    )}
                  >
                    <Icon className="size-4 opacity-75" aria-hidden />
                    {label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
    </div>
  )
}

type Found = {
  students: { id: number; name: string; admission_number: string; section: string | null }[]
  teachers: { id: number; name: string; employee_id: string }[]
  books: { id: number; title: string; author: string }[]
}

function Search() {
  const user = useUser()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const term = text.trim()
  const found = useGet<Found>(open && term.length > 1 ? '/search' : null, { q: term }, { keep: true })
  useEffect(() => {
    const listen = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setOpen((old) => !old)
      }
    }
    window.addEventListener('keydown', listen)
    return () => window.removeEventListener('keydown', listen)
  }, [])
  const go = (to: string) => {
    setOpen(false)
    setText('')
    void navigate(to)
  }
  const pages = navFor(user.role).flatMap((group) => group.items)
    .filter((item) => item.label.toLowerCase().includes(term.toLowerCase()))
  const data = term.length > 1 ? found.data : undefined
  const staff = STAFF.includes(user.role)
  return (
    <>
      <Button
        variant="outline" onClick={() => setOpen(true)}
        className="min-w-0 max-w-sm flex-1 justify-start overflow-hidden font-normal text-muted-foreground"
      >
        <SearchIcon /> {staff ? 'Find a student, book or page' : 'Find a book or page'}
        <kbd className="ml-auto font-sans text-xs max-sm:hidden">Ctrl K</kbd>
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="top-24 translate-y-0 p-0 sm:max-w-lg" showCloseButton={false} aria-describedby="">
          <DialogTitle className="sr-only">Search</DialogTitle>
          <Command shouldFilter={false}>
            <CommandInput value={text} onValueChange={setText} placeholder="Type a name or a page" />
            <CommandList className="max-h-96">
              {(term.length < 2 || !found.isFetching) && (
                <CommandEmpty>Nothing matches "{term}".</CommandEmpty>
              )}
              {data?.students.length ? (
                <CommandGroup heading="Students">
                  {data.students.map((s) => (
                    <CommandItem key={s.id} value={`s${s.id}`} onSelect={() => go(`/students/${s.id}`)}>
                      {s.name}
                      <span className="text-muted-foreground">
                        {s.section ?? 'Not enrolled'}, {s.admission_number}
                      </span>
                    </CommandItem>
                  ))}
                </CommandGroup>
              ) : null}
              {data?.teachers.length ? (
                <CommandGroup heading="Teachers">
                  {data.teachers.map((t) => (
                    <CommandItem key={t.id} value={`t${t.id}`} onSelect={() => go(`/teachers/${t.id}`)}>
                      {t.name} <span className="text-muted-foreground">{t.employee_id}</span>
                    </CommandItem>
                  ))}
                </CommandGroup>
              ) : null}
              {data?.books.length ? (
                <CommandGroup heading="Library">
                  {data.books.map((b) => (
                    <CommandItem
                      key={b.id} value={`b${b.id}`}
                      onSelect={() => go(`/library?q=${encodeURIComponent(b.title)}`)}
                    >
                      {b.title} <span className="text-muted-foreground">{b.author}</span>
                    </CommandItem>
                  ))}
                </CommandGroup>
              ) : null}
              {pages.length ? (
                <CommandGroup heading="Pages">
                  {pages.map((item) => (
                    <CommandItem key={item.to} value={`p${item.to}`} onSelect={() => go(item.to)}>
                      <item.icon /> {item.label}
                    </CommandItem>
                  ))}
                </CommandGroup>
              ) : null}
            </CommandList>
          </Command>
        </DialogContent>
      </Dialog>
    </>
  )
}

function PersonMenu() {
  const user = useUser()
  const theme = useTheme()
  const leave = useSend(() => send('POST', '/auth/logout'), {
    onDone: () => {
      queryClient.clear()
      queryClient.setQueryData(['/auth/me', undefined], null)
    },
  })
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" className="px-2">
          <UserIcon />
          <span className="max-w-32 truncate max-sm:sr-only">{user.name}</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-52">
        <DropdownMenuLabel>Signed in as {user.username}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild><Link to="/account"><SettingsIcon /> Your account</Link></DropdownMenuItem>
        <DropdownMenuItem onSelect={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>
          {theme === 'dark' ? <SunIcon /> : <MoonIcon />}
          {theme === 'dark' ? 'Light colours' : 'Dark colours'}
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => leave.mutate()}><LogOutIcon /> Sign out</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export function Waiting() {
  return (
    <div aria-busy="true" aria-label="Loading" className="space-y-4">
      <Skeleton className="h-8 w-56" />
      <Skeleton className="h-64 w-full" />
    </div>
  )
}

export function Layout() {
  const me = useMe()
  const location = useLocation()
  const [menu, setMenu] = useState(false)
  if (me.data === undefined) {
    if (me.error && (me.error as { status?: number }).status !== 401)
      return (
        <div className="mx-auto max-w-lg p-8">
          <Failed error={me.error} retry={() => void me.refetch()} />
        </div>
      )
    if (!me.error) return <div className="p-8"><Waiting /></div>
  }
  if (!me.data) {
    const next = location.pathname + location.search
    return <Navigate to={next === '/' ? '/login' : `/login?next=${encodeURIComponent(next)}`} replace />
  }
  if (me.data.must_change_password) return <Navigate to="/new-password" replace />
  return (
    <div className="lg:grid lg:grid-cols-[15rem_1fr] print:block">
      <a
        href="#content"
        className="sr-only z-50 bg-highlighter px-3 py-2 text-highlighter-ink focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        Skip to content
      </a>
      <aside className="sticky top-0 h-dvh max-lg:hidden print:hidden"><Navigation /></aside>
      <div className="min-w-0 lg:py-2 lg:pr-2 print:p-0">
        <div className="min-h-dvh bg-background lg:min-h-[calc(100dvh-1rem)] lg:rounded-lg lg:border print:border-0">
          <div className="flex items-center gap-3 border-b px-4 py-2.5 sm:px-8 print:hidden">
            <Sheet open={menu} onOpenChange={setMenu}>
              <SheetTrigger asChild>
                <Button variant="outline" size="icon" aria-label="Menu" className="lg:hidden"><MenuIcon /></Button>
              </SheetTrigger>
              <SheetContent side="left" className="bg-desk" aria-describedby="">
                <SheetTitle className="sr-only">Menu</SheetTitle>
                <Navigation onGo={() => setMenu(false)} />
              </SheetContent>
            </Sheet>
            <Search />
            <div className="ml-auto"><PersonMenu /></div>
          </div>
          <main id="content" tabIndex={-1} className="mx-auto max-w-6xl px-4 py-7 outline-none sm:px-8 print:p-0">
            <Suspense fallback={<Waiting />}><Outlet /></Suspense>
          </main>
        </div>
      </div>
      <ScrollRestoration />
    </div>
  )
}
