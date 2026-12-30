import { useState } from 'react'
import { PlusIcon } from 'lucide-react'
import { Confirm, FormDialog, Pick, type Values } from '@/components/app/form'
import { Empty, Loaded, PageHead, Pager, StudentLink, Tag, useFilters } from '@/components/app/page'
import { Button } from '@/components/ui/button'
import { send, useGet, useSend, useUser } from '@/lib/api'
import { useChild } from '@/lib/child'
import { fmtRange, sentence, useToday } from '@/lib/format'
import type { Leave, Paged } from '@/lib/types'

const TONE = { PENDING: 'wait', APPROVED: 'good', REJECTED: 'bad', CANCELLED: 'plain' } as const
const LABEL = { PENDING: 'Waiting', APPROVED: 'Approved', REJECTED: 'Turned down', CANCELLED: 'Cancelled' }

export default function LeavePage() {
  const user = useUser()
  const { child } = useChild()
  const today = useToday()
  const staff = user.role === 'ADMIN' || user.role === 'TEACHER'
  const filters = useFilters()
  const [asking, setAsking] = useState(false)
  const [deciding, setDeciding] = useState<{ leave: Leave; approve: boolean } | null>(null)
  const query = useGet<Paged<Leave>>('/leave', { status: filters.get('status'), page: filters.page }, { keep: true })
  const ask = useSend((body: Values) => send('POST', '/leave', body), { done: 'Request sent', quiet: true, onDone: () => setAsking(false) })
  const decide = useSend(
    (body: Values) => send('POST', `/leave/${deciding!.leave.id}/decision`, { ...body, approve: deciding!.approve }),
    { done: () => (deciding?.approve ? 'Leave approved' : 'Leave turned down'), quiet: true, onDone: () => setDeciding(null) },
  )
  return (
    <>
      <PageHead
        title="Leave requests"
        lead={user.role === 'TEACHER'
          ? 'Requests from the class you are class teacher for. Approved days are filled in on the register for you.'
          : staff ? 'Approved days are filled in on the register automatically.' : 'Tell the school about days off in advance.'}
      >
        {!staff && child?.enrollment && <Button onClick={() => setAsking(true)}><PlusIcon /> Request leave</Button>}
      </PageHead>
      <div className="mb-4">
        <Pick
          label="Status" none="Every request" value={filters.get('status')} onChange={(v) => filters.set({ status: String(v ?? '') })}
          options={Object.entries(LABEL).map(([value, label]) => ({ value, label }))}
        />
      </div>
      <Loaded query={query}>
        {(data) => (
          <>
            {data.items.length ? (
              <ul className="border-t">
                {data.items.map((l) => (
                  <li key={l.id} className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3 border-b py-4">
                    <div className="min-w-0">
                      <p>
                        {staff ? <StudentLink student={l.student} /> : <span className="font-medium">{l.student.name}</span>}{' '}
                        <span className="text-muted-foreground">{l.section.label}</span>
                      </p>
                      <p>{fmtRange(l.start_date, l.end_date)}</p>
                      <p className="max-w-prose break-words text-muted-foreground">{l.reason}</p>
                      {l.decided_by && (
                        <p className="mt-1 text-sm text-muted-foreground">
                          {LABEL[l.status]} by {l.decided_by}{l.decision_note && `: ${l.decision_note}`}
                        </p>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <Tag tone={TONE[l.status]}>{LABEL[l.status]}</Tag>
                      {l.status === 'PENDING' && (staff ? (
                        <>
                          <Button size="sm" variant="outline" onClick={() => setDeciding({ leave: l, approve: false })}>Turn down</Button>
                          <Button size="sm" onClick={() => setDeciding({ leave: l, approve: true })}>Approve</Button>
                        </>
                      ) : (
                        <Confirm
                          trigger={<Button size="sm" variant="outline">Cancel request</Button>} title="Cancel this request?"
                          body="The school will no longer consider it." action="Cancel request" done="Request cancelled"
                          run={() => send('POST', `/leave/${l.id}/cancel`)}
                        />
                      ))}
                    </div>
                  </li>
                ))}
              </ul>
            ) : <Empty title={filters.get('status') ? `No ${sentence(LABEL[filters.get('status') as keyof typeof LABEL] ?? '').toLowerCase()} requests` : 'No requests yet'} />}
            <Pager data={data} noun={['request', 'requests']} onPage={(page) => filters.set({ page })} />
          </>
        )}
      </Loaded>
      {asking && child && (
        <FormDialog
          title={`Request leave for ${user.role === 'STUDENT' ? 'yourself' : child.name}`} submit="Send request"
          initial={{ start_date: today, end_date: today }} onClose={() => setAsking(false)}
          onSave={(body) => ask.mutateAsync({ ...body, student_id: child.id })}
          fields={[
            { name: 'start_date', label: 'First day', type: 'date', half: true },
            { name: 'end_date', label: 'Last day', type: 'date', half: true },
            { name: 'reason', label: 'Reason', type: 'textarea', max: 500 },
          ]}
        />
      )}
      {deciding && (
        <FormDialog
          title={`${deciding.approve ? 'Approve' : 'Turn down'} leave for ${deciding.leave.student.name}`}
          description={fmtRange(deciding.leave.start_date, deciding.leave.end_date)}
          submit={deciding.approve ? 'Approve' : 'Turn down'} initial={{ note: '' }} onClose={() => setDeciding(null)}
          onSave={decide.mutateAsync}
          fields={[{ name: 'note', label: 'Note to the family', type: 'textarea', optional: true, max: 300 }]}
        />
      )}
    </>
  )
}
