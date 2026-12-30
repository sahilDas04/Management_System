import { useState, type ReactNode } from 'react'
import { PlusIcon } from 'lucide-react'
import { Confirm, FormDialog, type Field, type Values } from '@/components/app/form'
import { DataTable, Empty, Loaded, type Column } from '@/components/app/page'
import { Button } from '@/components/ui/button'
import { send, useGet, useSend } from '@/lib/api'

/** A list an administrator can add to, change and tidy up. */
export function Records<T extends { id: number }>({
  path, noun, name, columns, fields, blank = {}, empty, extra,
}: {
  path: string
  noun: string
  name: (row: T) => string
  columns: Column<T>[]
  fields: Field[]
  blank?: Values
  empty: ReactNode
  extra?: (row: T) => ReactNode
}) {
  const [open, setOpen] = useState<T | 'new' | null>(null)
  const query = useGet<T[]>(path)
  const save = useSend(
    (body: Values) => open === 'new' ? send('POST', path, body) : send('PUT', `${path}/${(open as T).id}`, body),
    { done: 'Saved', quiet: true, onDone: () => setOpen(null) },
  )
  return (
    <>
      <div className="mb-3 flex justify-end">
        <Button onClick={() => setOpen('new')}><PlusIcon /> Add {noun}</Button>
      </div>
      <Loaded query={query}>
        {(rows) => (
          <DataTable
            label={noun} rows={rows} rowKey={(r) => r.id} empty={<Empty title={`No ${noun} yet`}>{empty}</Empty>}
            columns={[...columns, {
              head: '', right: true,
              cell: (row) => (
                <span className="inline-flex gap-1">
                  {extra?.(row)}
                  <Button variant="outline" size="sm" onClick={() => setOpen(row)}>Edit</Button>
                  <Confirm
                    trigger={<Button variant="ghost" size="sm">Delete</Button>} title={`Delete ${name(row)}?`}
                    body="This only works while nothing else depends on it, so no history can be lost."
                    action="Delete" done="Deleted" run={() => send('DELETE', `${path}/${row.id}`)}
                  />
                </span>
              ),
            }]}
          />
        )}
      </Loaded>
      {open && (
        <FormDialog
          title={open === 'new' ? `Add ${noun}` : `Edit ${name(open)}`} submit={open === 'new' ? `Add ${noun}` : 'Save changes'}
          fields={fields} onClose={() => setOpen(null)} onSave={save.mutateAsync}
          initial={open === 'new' ? blank : Object.fromEntries(fields.map((f) => [f.name, (open as Values)[f.name]]))}
        />
      )}
    </>
  )
}
