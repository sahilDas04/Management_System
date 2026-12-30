import { useState } from 'react'
import { DownloadIcon, PrinterIcon } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router'
import { Confirm, FormDialog, Pick, SearchBox, choices, type Field, type Values } from '@/components/app/form'
import { DataTable, Empty, Facts, Loaded, PageHead, Pager, Section, StudentLink, Tag, useFilters } from '@/components/app/page'
import { feeLabel, feeTone } from '@/components/app/record'
import { Records } from '@/components/app/records'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { download, send, useGet, useOptions, useSend, useSite } from '@/lib/api'
import { fmtDate, plural, useMoney, useToday } from '@/lib/format'
import type { Fee, Num, Paged, Payment, Totals } from '@/lib/types'

const METHODS = [
  { value: 'CASH', label: 'Cash' }, { value: 'CARD', label: 'Card' }, { value: 'BANK', label: 'Bank transfer' },
  { value: 'ONLINE', label: 'Online' }, { value: 'OTHER', label: 'Other' },
]
const method = (value: string) => METHODS.find((m) => m.value === value)?.label ?? value

type Structure = {
  id: number; fee_type_id: number; year_id: number; classroom_id: number; amount: Num; due_date: string
  late_fee_amount: Num; late_fee_after_days: number; fee_type: string; year: string; classroom: string
}

function Bills() {
  const money = useMoney()
  const filters = useFilters()
  const options = useOptions().data
  const params = {
    q: filters.get('q'), status: filters.get('status'), section_id: filters.get('section'), year_id: filters.get('year'),
  }
  const sort = filters.get('sort') || 'due'
  const query = useGet<Paged<Fee> & { totals: Totals }>('/fees', { ...params, sort, page: filters.page }, { keep: true })
  return (
    <>
      <div className="mb-4 flex flex-wrap gap-2">
        <SearchBox label="Student or admission number" value={params.q} onChange={(q) => filters.set({ q })} />
        <Pick
          label="Status" none="Any status" value={params.status} onChange={(v) => filters.set({ status: String(v ?? '') })}
          options={[{ value: 'UNPAID', label: 'Not fully paid' }, ...Object.entries(feeLabel).map(([value, label]) => ({ value, label }))]}
        />
        <Pick label="Class" none="Every class" value={params.section_id} options={choices(options?.sections)} onChange={(v) => filters.set({ section: String(v ?? '') })} />
        <Pick label="Year" none="Any year" value={params.year_id} options={choices(options?.years)} onChange={(v) => filters.set({ year: String(v ?? '') })} />
        <Button variant="outline" className="ml-auto" onClick={() => void download('/fees/export', params)}><DownloadIcon /> Export</Button>
      </div>
      <Loaded query={query} rows={8}>
        {(data) => (
          <>
            {data.total > 0 && (
              <p className="mb-3">
                <strong>{money(data.totals.balance)}</strong> still to pay of {money(data.totals.due)} billed in this list.
              </p>
            )}
            <DataTable
              label="Fees" rows={data.items} rowKey={(f) => f.id} sort={sort} onSort={(s) => filters.set({ sort: s })}
              empty={<Empty title="No fees match">Bill a class from the Fee amounts tab.</Empty>}
              columns={[
                { head: 'Student', cell: (f) => <StudentLink student={f.student} /> },
                { head: 'Class', cell: (f) => f.section.label }, { head: 'Fee', cell: (f) => f.fee_type },
                { head: 'Due', sort: 'due', cell: (f) => fmtDate(f.due_date) },
                { head: 'Amount', sort: 'amount', right: true, cell: (f) => money(f.amount_due) },
                { head: 'Left to pay', right: true, cell: (f) => money(f.balance) },
                { head: 'Status', cell: (f) => <Tag tone={feeTone(f.status)}>{feeLabel[f.status]}</Tag> },
                { head: '', right: true, cell: (f) => <Button size="sm" variant="outline" asChild><Link to={`/fees/${f.id}`}>{f.status === 'PAID' ? 'Open' : 'Take payment'}</Link></Button> },
              ]}
            />
            <Pager data={data} noun={['fee', 'fees']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
    </>
  )
}

function Amounts() {
  const money = useMoney()
  const options = useOptions().data
  const types = useGet<{ id: number; name: string }[]>('/fee-types').data
  const [billing, setBilling] = useState<Structure | null>(null)
  const bill = useSend((body: Values) => send<{ assigned: number }>('POST', '/fees/assign', { ...body, fee_structure_id: billing!.id }), {
    done: ({ assigned }) => assigned ? `${plural(assigned, 'student')} billed` : 'Everyone was already billed',
    quiet: true, onDone: () => setBilling(null),
  })
  const fields: Field[] = [
    { name: 'fee_type_id', label: 'Fee', type: 'select', half: true, options: choices(types) },
    { name: 'classroom_id', label: 'Class', type: 'select', half: true, options: choices(options?.classrooms) },
    { name: 'year_id', label: 'School year', type: 'select', half: true, options: choices(options?.years) },
    { name: 'due_date', label: 'Due date', type: 'date', half: true },
    { name: 'amount', label: 'Amount', type: 'number' },
    { name: 'late_fee_amount', label: 'Late fee', type: 'number', half: true, hint: 'Recorded for reference; not added to bills.' },
    { name: 'late_fee_after_days', label: 'Days before it is late', type: 'number', half: true },
  ]
  return (
    <>
      <Records<Structure>
        path="/fee-structures" noun="fee amount" name={(s) => `${s.fee_type} for ${s.classroom}`} fields={fields}
        blank={{ year_id: options?.years.find((y) => y.is_current)?.id, late_fee_amount: 0, late_fee_after_days: 0 }}
        empty="Say what each class pays, then bill its students in one go."
        extra={(s) => <Button size="sm" onClick={() => setBilling(s)}>Bill students</Button>}
        columns={[
          { head: 'Fee', cell: (s) => <span className="font-medium">{s.fee_type}</span> }, { head: 'Class', cell: (s) => s.classroom },
          { head: 'Year', cell: (s) => s.year }, { head: 'Amount', right: true, cell: (s) => money(s.amount) }, { head: 'Due', cell: (s) => fmtDate(s.due_date) },
        ]}
      />
      {billing && (
        <FormDialog
          title={`Bill ${billing.classroom} for ${billing.fee_type}`} submit="Bill students" initial={{ section_id: null }} onClose={() => setBilling(null)}
          description={`Each active student is billed ${money(billing.amount)}, due ${fmtDate(billing.due_date)}. Students already billed are skipped.`}
          onSave={bill.mutateAsync}
          fields={[{
            name: 'section_id', label: 'Only this section', type: 'select', optional: true,
            options: choices(options?.sections.filter((s) => s.classroom_id === billing.classroom_id)),
          }]}
        />
      )}
    </>
  )
}

export function Fees() {
  const filters = useFilters()
  return (
    <>
      <PageHead title="Fees" />
      <Tabs value={filters.get('tab') || 'bills'} onValueChange={(tab) => filters.set({ tab: tab === 'bills' ? '' : tab })}>
        <div className="mb-5 overflow-x-auto border-b pb-1.5">
          <TabsList variant="line">
            <TabsTrigger value="bills">Student fees</TabsTrigger><TabsTrigger value="amounts">Fee amounts</TabsTrigger><TabsTrigger value="types">Kinds of fee</TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value="bills"><Bills /></TabsContent>
        <TabsContent value="amounts"><Amounts /></TabsContent>
        <TabsContent value="types">
          <Records<{ id: number; name: string; description: string }>
            path="/fee-types" noun="kind of fee" name={(t) => t.name} empty="Tuition, transport or exam fees, for example."
            fields={[{ name: 'name', label: 'Name', max: 100 }, { name: 'description', label: 'Description', type: 'textarea', optional: true, max: 1000 }]}
            columns={[{ head: 'Name', cell: (t) => <span className="font-medium">{t.name}</span> }, { head: 'Description', cell: (t) => t.description, className: 'whitespace-normal' }]}
          />
        </TabsContent>
      </Tabs>
    </>
  )
}

export function FeePage() {
  const id = Number(useParams().id)
  const money = useMoney()
  const today = useToday()
  const navigate = useNavigate()
  const [open, setOpen] = useState<'' | 'pay' | 'edit'>('')
  const query = useGet<Fee>(`/fees/${id}`)
  const pay = useSend((body: Values) => send<Payment>('POST', `/fees/${id}/payments`, body), {
    done: 'Payment recorded', quiet: true, onDone: (made) => void navigate(`/receipts/${made.id}`),
  })
  const save = useSend((body: Values) => send('PUT', `/fees/${id}`, body), { done: 'Changes saved', quiet: true, onDone: () => setOpen('') })
  return (
    <Loaded query={query}>
      {(fee) => (
        <>
          <PageHead
            title={`${fee.fee_type} for ${fee.student.name}`} back={{ to: '/fees', label: 'Fees' }}
            lead={<><Tag tone={feeTone(fee.status)}>{feeLabel[fee.status]}</Tag>. {Number(fee.balance) > 0 ? `${money(fee.balance)} left to pay.` : 'Nothing left to pay.'}</>}
          >
            {Number(fee.paid) === 0 && (
              <Confirm
                trigger={<Button variant="outline">Delete</Button>} title="Remove this fee?" body={`${fee.student.name} will no longer owe it.`}
                action="Remove fee" done="Fee removed" run={() => send('DELETE', `/fees/${id}`)} onDone={() => void navigate('/fees')}
              />
            )}
            <Button variant="outline" onClick={() => setOpen('edit')}>Change amount</Button>
            {Number(fee.balance) > 0 && <Button onClick={() => setOpen('pay')}>Take payment</Button>}
          </PageHead>
          <div className="grid gap-x-12 gap-y-9 lg:grid-cols-[2fr_3fr]">
            <Facts items={[
              ['Student', <StudentLink key="s" student={fee.student} />], ['Class', `${fee.section.label}, ${fee.year}`], ['Billed', money(fee.amount_due)],
              ['Paid', money(fee.paid)], ['Due', fmtDate(fee.due_date)],
            ]} />
            <Section title="Payments">
              <DataTable
                label="Payments" rows={fee.payments ?? []} rowKey={(p) => p.id} empty={<Empty title="Nothing paid yet" />}
                columns={[
                  { head: 'Date', cell: (p) => fmtDate(p.payment_date) }, { head: 'Amount', right: true, cell: (p) => money(p.amount) },
                  { head: 'How', cell: (p) => method(p.method) },
                  { head: 'Receipt', cell: (p) => <Link className="text-primary underline underline-offset-4" to={`/receipts/${p.id}`}>{p.receipt_number}</Link> },
                ]}
              />
            </Section>
          </div>
          {open === 'pay' && (
            <FormDialog
              title="Take a payment" submit="Record payment" onClose={() => setOpen('')} onSave={pay.mutateAsync}
              description={`${money(fee.balance)} is left to pay. This records money you have received; it does not charge a card.`}
              initial={{ amount: Number(fee.balance), payment_date: today, method: 'CASH' }}
              fields={[
                { name: 'amount', label: 'Amount received', type: 'number', half: true }, { name: 'payment_date', label: 'Date', type: 'date', half: true },
                { name: 'method', label: 'How it was paid', type: 'select', half: true, options: METHODS },
                { name: 'reference', label: 'Reference', half: true, optional: true, max: 100, hint: 'Never a card number.' },
                { name: 'notes', label: 'Notes', type: 'textarea', optional: true, max: 1000 },
              ]}
            />
          )}
          {open === 'edit' && (
            <FormDialog
              title="Change this fee" submit="Save changes" onClose={() => setOpen('')} onSave={save.mutateAsync}
              initial={{ amount_due: Number(fee.amount_due), due_date: fee.due_date }}
              fields={[{ name: 'amount_due', label: 'Amount', type: 'number', half: true, hint: 'Lower it for a discount or scholarship.' }, { name: 'due_date', label: 'Due', type: 'date', half: true }]}
            />
          )}
        </>
      )}
    </Loaded>
  )
}

export function Receipt() {
  const { id } = useParams()
  const money = useMoney()
  const { school_name } = useSite()
  const query = useGet<{ payment: Payment; fee: Fee }>(`/payments/${id}`)
  return (
    <Loaded query={query}>
      {({ payment, fee }) => (
        <div className="max-w-xl">
          <p className="mb-6 hidden border-b-2 border-foreground pb-2 text-xl font-bold print:block">{school_name}</p>
          <PageHead title="Fee receipt" lead={payment.receipt_number}>
            <Button onClick={() => window.print()}><PrinterIcon /> Print or save as PDF</Button>
          </PageHead>
          <p className="mb-4 text-3xl font-bold">{money(payment.amount)}</p>
          <Facts items={[
            ['Received', fmtDate(payment.payment_date)], ['From', `${fee.student.name} (${fee.student.admission_number})`],
            ['Class', `${fee.section.label}, ${fee.year}`], ['For', fee.fee_type], ['Paid by', method(payment.method)],
            ...(payment.reference ? [['Reference', payment.reference] as [string, string]] : []),
            ['Taken by', payment.received_by], ['Fee total', money(fee.amount_due)], ['Still to pay', money(fee.balance)],
          ]} />
        </div>
      )}
    </Loaded>
  )
}
