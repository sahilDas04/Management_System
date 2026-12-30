import { useEffect, useState, type ReactNode } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router'
import { toast } from 'sonner'
import { RecordForm, type Field } from '@/components/app/form'
import { MarkGlyph } from '@/components/app/marks'
import { Button } from '@/components/ui/button'
import { queryClient, send, useMe, useSite } from '@/lib/api'
import type { Me, Status } from '@/lib/types'

const signedIn = (me: Me) => queryClient.setQueryData(['/auth/me', undefined], me)

/** A page of the register, filled in the way a real week looks. */
function RegisterPage() {
  const status = (row: number, col: number): Status => {
    const n = (row * 37 + col * 61 + row * col * 13) % 97
    return n < 5 ? 'ABSENT' : n < 9 ? 'LATE' : n < 11 ? 'LEAVE' : 'PRESENT'
  }
  return (
    <div aria-hidden className="h-full overflow-hidden border-l bg-background max-lg:hidden">
      <div className="grid h-full grid-cols-[3.500rem_1fr]">
        <div className="border-r-2 border-destructive/60">
          {Array.from({ length: 40 }, (_, row) => (
            <div key={row} className="flex h-9 items-center justify-end border-b border-ruling/70 pr-3 text-sm text-muted-foreground">
              {row + 1}
            </div>
          ))}
        </div>
        <div>
          {Array.from({ length: 40 }, (_, row) => (
            <div key={row} className="flex h-9 items-center gap-5 overflow-hidden border-b border-ruling/70 pl-5">
              {Array.from({ length: 40 }, (_, col) => (
                <MarkGlyph
                  key={col} status={status(row, col)}
                  className={col % 6 === 5 ? 'mr-4' : undefined}
                />
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

function Frame({ title, children }: { title: string; children: ReactNode }) {
  const { school_name } = useSite()
  useEffect(() => {
    document.title = `${title} | ${school_name}`
  }, [title, school_name])
  return (
    <div className="grid h-dvh bg-background lg:grid-cols-[minmax(26rem,2fr)_3fr]">
      <main className="flex flex-col overflow-y-auto px-6 py-8 sm:px-12">
        <p className="flex items-center gap-2.5 font-bold">
          <img src="/favicon.svg" alt="" className="size-8" /> {school_name}
        </p>
        <div className="my-auto w-full max-w-sm py-10">
          <h1 className="mb-6 text-3xl font-bold">{title}</h1>
          {children}
        </div>
      </main>
      <RegisterPage />
    </div>
  )
}

export function Login() {
  const me = useMe()
  const [search] = useSearchParams()
  if (me.data) {
    const next = search.get('next') ?? '/'
    const safe = /^\/(?![/\\])/.test(next) ? next : '/'
    return <Navigate to={me.data.must_change_password ? '/new-password' : safe} replace />
  }
  return (
    <Frame title="Sign in">
      <RecordForm
        submit="Sign in" initial={{}}
        fields={[
          { name: 'username', label: 'Username', autoComplete: 'username' },
          { name: 'password', label: 'Password', type: 'password', autoComplete: 'current-password' },
        ]}
        onSave={async (body) => signedIn(await send<Me>('POST', '/auth/login', body))}
      />
      <p className="mt-6 text-muted-foreground">
        <Link to="/forgot-password" className="text-primary underline underline-offset-4">Forgotten your password?</Link>
        <br />
        Students and parents get their sign-in details from the school office.
      </p>
    </Frame>
  )
}

export function Forgot() {
  const [sent, setSent] = useState('')
  return (
    <Frame title="Reset your password">
      {sent ? (
        <p role="status">{sent} The link works for one hour.</p>
      ) : (
        <RecordForm
          submit="Email me a link" initial={{}}
          fields={[{
            name: 'email', label: 'Email address', type: 'email', autoComplete: 'email',
            hint: 'Use the address the school has for you. If it has none, ask the office for a new password.',
          }]}
          onSave={async (body) =>
            setSent((await send<{ detail: string }>('POST', '/auth/forgot-password', body)).detail)}
        />
      )}
      <Link to="/login" className="mt-6 inline-block text-primary underline underline-offset-4">Back to sign in</Link>
    </Frame>
  )
}

const NEW: Field = {
  name: 'new_password', label: 'New password', type: 'password', autoComplete: 'new-password',
  hint: 'At least 10 characters, without your name in it.',
}

export function Reset() {
  const navigate = useNavigate()
  // The token sits after the # so it never reaches server logs.
  const [token] = useState(() => window.location.hash.slice(1))
  useEffect(() => window.history.replaceState(window.history.state, '', window.location.pathname), [])
  return (
    <Frame title="Choose a new password">
      {token ? (
        <RecordForm
          submit="Save password" initial={{}} fields={[NEW]}
          onSave={async (body) => {
            await send('POST', '/auth/reset-password', { ...body, token })
            toast.success('Password saved. Sign in with it now.')
            void navigate('/login')
          }}
        />
      ) : (
        <p>
          This link is incomplete.{' '}
          <Link to="/forgot-password" className="text-primary underline underline-offset-4">Ask for a new one</Link>.
        </p>
      )}
    </Frame>
  )
}

export function PasswordForm({ onDone }: { onDone?: () => void }) {
  const [round, setRound] = useState(0)
  return (
    <RecordForm
      key={round} submit="Change password" initial={{}}
      fields={[
        { name: 'current_password', label: 'Current password', type: 'password', autoComplete: 'current-password' },
        NEW,
      ]}
      onSave={async (body) => {
        signedIn(await send<Me>('POST', '/auth/change-password', body))
        toast.success('Password changed. Other devices have been signed out.')
        setRound(round + 1)
        onDone?.()
      }}
    />
  )
}

export function NewPassword() {
  const me = useMe()
  if (me.data === null || me.error) return <Navigate to="/login" replace />
  if (me.data && !me.data.must_change_password) return <Navigate to="/" replace />
  return (
    <Frame title="Choose your own password">
      <p className="mb-6 text-muted-foreground">
        The one you were given is temporary. Pick something only you know.
      </p>
      <PasswordForm />
      <Button
        variant="link" className="mt-4 px-0"
        onClick={async () => {
          await send('POST', '/auth/logout').catch(() => undefined)
          queryClient.setQueryData(['/auth/me', undefined], null)
        }}
      >
        Sign out
      </Button>
    </Frame>
  )
}
