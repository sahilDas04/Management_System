import { useId, useState, type FormEvent, type ReactNode } from 'react'
import { ChevronsUpDownIcon, CopyIcon } from 'lucide-react'
import { toast } from 'sonner'
import {
  AlertDialog, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import {
  Command, CommandEmpty, CommandInput, CommandItem, CommandList,
} from '@/components/ui/command'
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { ApiError, message, useGet, useSend } from '@/lib/api'
import type { Paged, Slip, StudentRow } from '@/lib/types'
import { cn } from '@/lib/utils'

export type Choice = { value: string | number; label: string }
// oxlint-disable-next-line typescript/no-explicit-any -- forms hold whatever their fields say
export type Values = Record<string, any>
export type Field = {
  name: string
  label: string
  type?:
    | 'text' | 'email' | 'tel' | 'password' | 'number' | 'date' | 'time' | 'textarea'
    | 'select' | 'switch' | 'checks' | 'student'
  options?: Choice[] | ((values: Values) => Choice[])
  optional?: boolean
  hint?: string
  half?: boolean
  show?: (values: Values) => boolean
  max?: number
  autoComplete?: string
  /** Fields to empty when this one changes, such as section when class changes. */
  clears?: string[]
}

const NONE = '__none__'

/** A shadcn select that copes with "nothing chosen" and numeric values. */
export function Pick({
  value, onChange, options, placeholder = 'Choose', none, id, invalid, className, label, describedBy,
}: {
  value: string | number | null | undefined
  onChange: (value: string | number | null) => void
  options: Choice[]
  placeholder?: string
  /** Adds a choice that clears the value, with this wording. */
  none?: string
  id?: string
  invalid?: boolean
  className?: string
  label?: string
  describedBy?: string
}) {
  const known = options.some((option) => String(option.value) === String(value))
  return (
    <Select
      value={known ? String(value) : none ? NONE : ''}
      onValueChange={(text) => {
        // Radix reports '' while its options are being replaced; that is not a choice.
        if (text === '') return
        onChange(options.find((option) => String(option.value) === text)?.value ?? null)
      }}
    >
      <SelectTrigger
        id={id} aria-invalid={invalid} aria-label={label} aria-describedby={describedBy}
        className={cn('bg-background', className)}
      >
        <SelectValue placeholder={options.length || none ? placeholder : 'Nothing to choose yet'} />
      </SelectTrigger>
      <SelectContent>
        {none && <SelectItem value={NONE}>{none}</SelectItem>}
        {options.map((option) => (
          <SelectItem key={option.value} value={String(option.value)}>
            {option.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

export function StudentPick({
  value, onChange, id, invalid, describedBy,
}: {
  value: number | null
  onChange: (id: number | null) => void
  id?: string
  invalid?: boolean
  describedBy?: string
}) {
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [chosen, setChosen] = useState('')
  const found = useGet<Paged<StudentRow>>(
    open ? '/students' : null, { q: text, status: 'active', size: 8 }, { keep: true },
  )
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          id={id} type="button" variant="outline" role="combobox" aria-expanded={open}
          aria-invalid={invalid} aria-describedby={describedBy}
          className="w-full justify-between border-input font-normal"
        >
          <span className={cn('truncate', !value && 'text-muted-foreground')}>
            {value ? chosen || `Student ${value}` : 'Search by name or admission number'}
          </span>
          <ChevronsUpDownIcon className="text-muted-foreground" />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-(--radix-popover-trigger-width) p-0">
        <Command shouldFilter={false}>
          <CommandInput value={text} onValueChange={setText} placeholder="Name or admission number" />
          <CommandList>
            {found.data && <CommandEmpty>No active student matches that.</CommandEmpty>}
            {found.data?.items.map((student) => (
              <CommandItem
                key={student.id} value={String(student.id)}
                onSelect={() => {
                  setChosen(`${student.name} (${student.admission_number})`)
                  onChange(student.id)
                  setOpen(false)
                }}
              >
                {student.name}
                <span className="text-muted-foreground">
                  {student.enrollment?.section.label ?? 'Not enrolled'}, {student.admission_number}
                </span>
              </CommandItem>
            ))}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  )
}

function Control({
  field, values, set, id, error, describedBy,
}: {
  field: Field
  values: Values
  set: (value: unknown) => void
  id: string
  error?: string
  describedBy?: string
}) {
  const value = values[field.name]
  const options = typeof field.options === 'function' ? field.options(values) : (field.options ?? [])
  const shared = { id, 'aria-invalid': Boolean(error), 'aria-describedby': describedBy }
  switch (field.type) {
    case 'textarea':
      return (
        <Textarea
          {...shared} value={value ?? ''} rows={4} maxLength={field.max}
          onChange={(event) => set(event.target.value)}
        />
      )
    case 'select':
      return (
        <Pick
          id={id} value={value} onChange={set} options={options} invalid={Boolean(error)}
          none={field.optional ? 'None' : undefined} className="w-full" describedBy={describedBy}
        />
      )
    case 'student':
      return (
        <StudentPick
          id={id} value={value ?? null} onChange={set} invalid={Boolean(error)} describedBy={describedBy}
        />
      )
    case 'checks':
      return (
        <div role="group" aria-labelledby={`${id}-label`} className="grid grid-cols-2 gap-2">
          {options.length ? options.map((option) => (
            <label key={option.value} className="flex items-center gap-2">
              <Checkbox
                checked={(value ?? []).includes(option.value)}
                onCheckedChange={(on) =>
                  set(on
                    ? [...(value ?? []), option.value]
                    : (value ?? []).filter((item: unknown) => item !== option.value))
                }
              />
              {option.label}
            </label>
          )) : <span className="text-muted-foreground">Nothing to choose yet</span>}
        </div>
      )
    default:
      return (
        <Input
          {...shared} type={field.type ?? 'text'} value={value ?? ''} maxLength={field.max}
          autoComplete={field.autoComplete ?? 'off'}
          step={field.type === 'number' ? 'any' : undefined}
          onChange={(event) => set(event.target.value)}
        />
      )
  }
}

/** Turns what is in the inputs into what the API expects. */
function clean(fields: Field[], values: Values): Values {
  const out: Values = { ...values }
  for (const field of fields) {
    const value = out[field.name]
    if (field.type === 'number') out[field.name] = value === '' || value == null ? null : Number(value)
    else if (field.type === 'date' || field.type === 'time') out[field.name] = value || null
    else if (field.type === 'select' || field.type === 'student') out[field.name] = value ?? null
    else if (field.type === 'checks') out[field.name] = value ?? []
    else if (field.type === 'switch') out[field.name] = Boolean(value)
    else out[field.name] = value ?? ''
  }
  return out
}

function missing(field: Field, value: unknown) {
  if (field.optional || field.type === 'switch' || field.type === 'checks') return null
  return value === '' || value === null || value === undefined
    ? field.type === 'select' || field.type === 'student' ? 'Choose one.' : 'Fill this in.'
    : null
}

/** One form for the whole app: labels, server errors beside their fields, and a single save. */
export function RecordForm({
  fields, initial, submit, onSave, footer, className,
}: {
  fields: Field[]
  initial: Values
  submit: string
  onSave: (values: Values) => Promise<unknown>
  footer?: (button: ReactNode) => ReactNode
  className?: string
}) {
  const prefix = useId()
  const [values, setValues] = useState<Values>(initial)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  const shown = fields.filter((field) => !field.show || field.show(values))

  async function save(event: FormEvent) {
    event.preventDefault()
    event.stopPropagation()
    if (busy) return
    const body = clean(fields, values)
    const blanks = Object.fromEntries(
      shown.flatMap((field) => {
        const text = missing(field, body[field.name])
        return text ? [[field.name, text]] : []
      }),
    )
    setErrors(blanks)
    setProblem('')
    const first = shown.find((field) => blanks[field.name])
    if (first) {
      document.getElementById(`${prefix}${first.name}`)?.focus()
      return
    }
    setBusy(true)
    try {
      await onSave(body)
    } catch (error) {
      const found = error instanceof ApiError ? error.fields : {}
      const here = shown.filter((field) => found[field.name])
      setErrors(Object.fromEntries(here.map((field) => [field.name, found[field.name]])))
      const elsewhere = Object.entries(found)
        .filter(([name]) => !here.some((field) => field.name === name))
        .map(([, text]) => text)
      setProblem(elsewhere.length ? elsewhere.join(' ') : here.length ? '' : message(error))
      if (here[0]) document.getElementById(`${prefix}${here[0].name}`)?.focus()
    } finally {
      setBusy(false)
    }
  }

  const button = (
    <Button type="submit" disabled={busy}>
      {busy ? 'Saving…' : submit}
    </Button>
  )
  return (
    <form onSubmit={save} noValidate className={cn('grid gap-4', className)}>
      {problem && (
        <p role="alert" className="border-l-4 border-destructive py-1 pl-3 font-medium">
          {problem}
        </p>
      )}
      <div className="grid grid-cols-2 gap-x-4 gap-y-4">
        {shown.map((field) => {
          const id = `${prefix}${field.name}`
          const error = errors[field.name]
          const described = error || field.hint ? `${id}-note` : undefined
          const set = (value: unknown) => {
            setValues((old) => ({
              ...old,
              ...Object.fromEntries((field.clears ?? []).map((name) => [name, null])),
              [field.name]: value,
            }))
            setErrors(({ [field.name]: _gone, ...rest }) => rest)
          }
          const note = described && (
            <p id={described} className={cn('text-sm', error ? 'font-medium text-destructive' : 'text-muted-foreground')}>
              {error || field.hint}
            </p>
          )
          return field.type === 'switch' ? (
            <div key={field.name} className="col-span-2 grid gap-1">
              <div className="flex items-center gap-3">
                <Switch
                  id={id} checked={Boolean(values[field.name])} onCheckedChange={set}
                  aria-describedby={described}
                />
                <Label htmlFor={id}>{field.label}</Label>
              </div>
              {note}
            </div>
          ) : (
            <div
              key={field.name}
              className={cn('grid content-start gap-1.5', field.half ? 'col-span-2 sm:col-span-1' : 'col-span-2')}
            >
              <Label htmlFor={field.type === 'checks' ? undefined : id} id={`${id}-label`}>
                {field.label}
                {field.optional && <span className="font-normal text-muted-foreground">(optional)</span>}
              </Label>
              <Control field={field} values={values} set={set} id={id} error={error} describedBy={described} />
              {note}
            </div>
          )
        })}
      </div>
      {footer ? footer(button) : <div>{button}</div>}
    </form>
  )
}

export function FormDialog({
  title, description, onClose, wide, ...form
}: {
  title: string
  description?: ReactNode
  onClose: () => void
  wide?: boolean
} & Omit<Parameters<typeof RecordForm>[0], 'footer' | 'className'>) {
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent
        className={cn('max-h-[calc(100dvh-2rem)] overflow-y-auto', wide ? 'sm:max-w-2xl' : 'sm:max-w-lg')}
        aria-describedby={description ? undefined : ''}
      >
        <DialogHeader>
          <DialogTitle className="pr-8 text-lg font-bold">{title}</DialogTitle>
          {description && <DialogDescription>{description}</DialogDescription>}
        </DialogHeader>
        <RecordForm
          {...form}
          footer={(button) => (
            <DialogFooter>
              <Button type="button" variant="outline" onClick={onClose}>Cancel</Button>
              {button}
            </DialogFooter>
          )}
        />
      </DialogContent>
    </Dialog>
  )
}

/** Asks before doing something that is hard to undo. Stays open and explains if it fails. */
export function Confirm({
  trigger, title, body, action, run, done, onDone, destructive = true,
}: {
  trigger: ReactNode
  title: string
  body: string
  action: string
  run: () => Promise<unknown>
  done: string
  onDone?: () => void
  destructive?: boolean
}) {
  const [open, setOpen] = useState(false)
  const act = useSend(run, {
    done, quiet: true,
    onDone: () => {
      setOpen(false)
      onDone?.()
    },
  })
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        act.reset()
        setOpen(next)
      }}
    >
      <AlertDialogTrigger asChild>{trigger}</AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="font-bold">{title}</AlertDialogTitle>
          <AlertDialogDescription>{body}</AlertDialogDescription>
          {act.error && (
            <p role="alert" className="border-l-4 border-destructive py-1 pl-3 text-left text-sm font-medium">
              {message(act.error)}
            </p>
          )}
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <Button
            variant={destructive ? 'destructive' : 'default'} disabled={act.isPending}
            onClick={() => act.mutate()}
          >
            {action}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

/** Shows a new password the only time it is ever visible. */
export function PasswordSlip({ slip, onClose }: { slip: Slip; onClose: () => void }) {
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="text-lg font-bold">Sign-in details</DialogTitle>
          <DialogDescription>
            Write these down or copy them now. The password is not shown again, and must be changed at
            the first sign-in.
          </DialogDescription>
        </DialogHeader>
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 border-y py-4 text-base">
          <dt className="text-muted-foreground">Username</dt>
          <dd className="font-medium break-all">{slip.username}</dd>
          <dt className="text-muted-foreground">Password</dt>
          <dd className="font-medium break-all">{slip.temporary_password}</dd>
        </dl>
        <div className="flex justify-end gap-2">
          <Button
            variant="outline"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(
                  `Username: ${slip.username}\nPassword: ${slip.temporary_password}`,
                )
                toast.success('Copied')
              } catch {
                toast.error('Copying is blocked here. Select the text instead.')
              }
            }}
          >
            <CopyIcon /> Copy
          </Button>
          <Button onClick={onClose}>I have it</Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}

export const choices = (rows: { id: number; name?: string; label?: string }[] = []): Choice[] =>
  rows.map((row) => ({ value: row.id, label: row.label ?? row.name ?? '' }))

/** A search box that waits for a pause in typing. */
export function SearchBox({
  value, onChange, label,
}: {
  value: string
  onChange: (value: string) => void
  label: string
}) {
  const [text, setText] = useState(value)
  const [sent, setSent] = useState(value)
  const [timer, setTimer] = useState<ReturnType<typeof setTimeout>>()
  if (value !== sent) {
    // The address changed some other way, such as the back button.
    setSent(value)
    setText(value)
  }
  return (
    <Input
      type="search" value={text} aria-label={label} placeholder={label} maxLength={100}
      className="w-full bg-background sm:w-72"
      onChange={(event) => {
        const next = event.target.value
        setText(next)
        clearTimeout(timer)
        setTimer(
          setTimeout(() => {
            setSent(next)
            onChange(next)
          }, 250),
        )
      }}
    />
  )
}
