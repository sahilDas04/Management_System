import { useEffect, type ReactNode } from 'react'
import type { UseQueryResult } from '@tanstack/react-query'
import { ArrowLeftIcon, ChevronLeftIcon, ChevronRightIcon, RotateCwIcon } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from '@/components/ui/table'
import { message, url, useSite } from '@/lib/api'
import { plural } from '@/lib/format'
import type { Paged } from '@/lib/types'
import { cn } from '@/lib/utils'

export function PageHead({
  title, children, back, lead,
}: {
  title: string
  children?: ReactNode
  back?: { to: string; label: string }
  lead?: ReactNode
}) {
  const { school_name } = useSite()
  useEffect(() => {
    document.title = `${title} | ${school_name}`
  }, [title, school_name])
  return (
    <header className="mb-6">
      {back && (
        <Link
          to={back.to}
          className="mb-2 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground hover:underline print:hidden"
        >
          <ArrowLeftIcon className="size-3.5" aria-hidden />
          {back.label}
        </Link>
      )}
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h1 className="text-2xl leading-tight font-bold break-words">{title}</h1>
          {lead && <div className="mt-1 max-w-prose text-muted-foreground">{lead}</div>}
        </div>
        {children && <div className="flex flex-wrap gap-2 print:hidden">{children}</div>}
      </div>
    </header>
  )
}

export function Section({
  title, action, children, className,
}: {
  title: string
  action?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section className={cn('min-w-0', className)}>
      <div className="mb-2 flex min-h-8 items-end justify-between gap-4 border-b-2 border-foreground pb-1.5">
        <h2 className="text-base font-bold">{title}</h2>
        {action && <div className="text-sm print:hidden">{action}</div>}
      </div>
      {children}
    </section>
  )
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="border-b py-8">
      <p className="font-medium">{title}</p>
      {children && <div className="mt-1 max-w-prose text-muted-foreground">{children}</div>}
    </div>
  )
}

export function Failed({ error, retry }: { error: unknown; retry?: () => void }) {
  return (
    <div role="alert" className="border-l-4 border-destructive py-2 pl-4">
      <p className="font-medium">{message(error)}</p>
      {retry && (
        <Button variant="outline" size="sm" className="mt-3" onClick={retry}>
          <RotateCwIcon /> Try again
        </Button>
      )}
    </div>
  )
}

export function Loaded<T>({
  query, children, rows = 5,
}: {
  query: UseQueryResult<T, Error>
  children: (data: T) => ReactNode
  rows?: number
}) {
  if (query.data !== undefined) return children(query.data)
  if (query.error) return <Failed error={query.error} retry={() => void query.refetch()} />
  return (
    <div aria-busy="true" aria-label="Loading" className="space-y-3 py-2">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-8 w-full" />
      ))}
    </div>
  )
}

export type Column<T> = {
  head: string
  cell: (row: T) => ReactNode
  /** Sort name understood by the server. */
  sort?: string
  right?: boolean
  className?: string
}

export function DataTable<T>({
  columns, rows, rowKey, empty, sort, onSort, label,
}: {
  columns: Column<T>[]
  rows: T[]
  rowKey: (row: T) => string | number
  empty: ReactNode
  sort?: string
  onSort?: (sort: string) => void
  label: string
}) {
  if (!rows.length) return empty
  return (
    <Table aria-label={label}>
      <TableHeader>
        <TableRow className="border-ruling hover:bg-transparent">
          {columns.map((column, i) => {
            const active = column.sort && sort?.replace('-', '') === column.sort
            const down = sort?.startsWith('-')
            return (
              <TableHead
                key={i}
                aria-sort={active ? (down ? 'descending' : 'ascending') : undefined}
                className={cn('text-muted-foreground', column.right && 'text-right', column.className)}
              >
                {column.sort && onSort ? (
                  <button
                    type="button"
                    className="font-medium hover:text-foreground hover:underline"
                    onClick={() => onSort(active && !down ? `-${column.sort}` : column.sort!)}
                  >
                    {column.head}
                    {active && <span aria-hidden> {down ? '↓' : '↑'}</span>}
                  </button>
                ) : (
                  column.head || <span className="sr-only">Actions</span>
                )}
              </TableHead>
            )
          })}
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={rowKey(row)}>
            {columns.map((column, i) => (
              <TableCell key={i} className={cn(column.right && 'text-right', column.className)}>
                {column.cell(row)}
              </TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

/** Filters live in the address bar, so a view can be bookmarked and survives going back. */
export function useFilters() {
  const [search, setSearch] = useSearchParams()
  return {
    get: (name: string) => search.get(name) ?? '',
    page: Math.max(1, Number.parseInt(search.get('page') ?? '1', 10) || 1),
    set: (changes: Record<string, string>) =>
      setSearch(
        (old) => {
          const next = new URLSearchParams(old)
          if (!('page' in changes)) next.delete('page')
          for (const [key, value] of Object.entries(changes))
            if (value) next.set(key, value)
            else next.delete(key)
          return next
        },
        { replace: true },
      ),
  }
}

export function Pager<T>({
  data, onPage, noun,
}: {
  data: Paged<T>
  onPage: (page: string) => void
  noun: [string, string]
}) {
  const last = Math.max(1, Math.ceil(data.total / data.size))
  if (!data.total) return null
  return (
    <nav aria-label="Pages" className="mt-3 flex items-center justify-between gap-4 text-sm text-muted-foreground">
      <span>{plural(data.total, ...noun)}</span>
      {last > 1 && (
        <span className="flex items-center gap-2">
          Page {data.page} of {last}
          <Button
            variant="outline" size="icon-sm" aria-label="Previous page"
            disabled={data.page <= 1} onClick={() => onPage(String(data.page - 1))}
          >
            <ChevronLeftIcon />
          </Button>
          <Button
            variant="outline" size="icon-sm" aria-label="Next page"
            disabled={data.page >= last} onClick={() => onPage(String(data.page + 1))}
          >
            <ChevronRightIcon />
          </Button>
        </span>
      )}
    </nav>
  )
}

export function Photo({
  person, kind = 'students', className,
}: {
  person: { id: number; name: string; has_photo: boolean }
  kind?: 'students' | 'teachers'
  className?: string
}) {
  const initials = person.name.split(/\s+/).map((part) => part[0]).slice(0, 2).join('')
  return (
    <Avatar className={cn('rounded-md after:rounded-md', className)}>
      {person.has_photo && (
        <AvatarImage src={url(`/photos/${kind}/${person.id}`)} alt="" className="rounded-md" />
      )}
      <AvatarFallback className="rounded-md bg-secondary text-xs font-medium text-secondary-foreground">
        {initials}
      </AvatarFallback>
    </Avatar>
  )
}

export function StudentLink({ student }: { student: { id: number; name: string } }) {
  return (
    <Link to={`/students/${student.id}`} className="font-medium hover:underline">
      {student.name}
    </Link>
  )
}

const TONES = {
  good: 'text-tick',
  bad: 'text-destructive',
  wait: 'bg-highlighter text-highlighter-ink px-1.5 rounded-sm',
  plain: 'text-muted-foreground',
}
export function Tag({ tone, children }: { tone: keyof typeof TONES; children: ReactNode }) {
  return <span className={cn('font-medium whitespace-nowrap', TONES[tone])}>{children}</span>
}

/** A definition list of facts. */
export function Facts({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[minmax(7rem,auto)_1fr] text-sm">
      {items.map(([name, value]) => (
        <div key={name} className="col-span-2 grid grid-cols-subgrid border-b py-2">
          <dt className="pr-4 text-muted-foreground">{name}</dt>
          <dd className="min-w-0 break-words">{value || <span className="text-muted-foreground">Not set</span>}</dd>
        </div>
      ))}
    </dl>
  )
}
