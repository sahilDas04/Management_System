import { useEffect } from 'react'
import { Link, useRouteError } from 'react-router'
import { PageHead } from '@/components/app/page'
import { Button } from '@/components/ui/button'

export function NotFound() {
  return (
    <>
      <PageHead title="There is no page here" lead="The address may be mistyped, or the record may have been removed." />
      <Button asChild><Link to="/">Go to today</Link></Button>
    </>
  )
}

const RELOADED = 'reloaded-for-update'

/** Shown in place of a page that failed, so the rest of the app keeps working. */
export function Broken() {
  const error = useRouteError()
  // After an update the old page may ask for files that are gone. One reload fixes that.
  const stale = error instanceof Error && /dynamically imported module|module script failed|preload/i.test(error.message)
  useEffect(() => {
    console.error(error)
    try {
      if (stale && !sessionStorage.getItem(RELOADED)) {
        sessionStorage.setItem(RELOADED, '1')
        window.location.reload()
      }
    } catch {
      // Without session storage, leave the reload to the person.
    }
  }, [error, stale])
  return (
    <div role="alert" className="mx-auto max-w-lg p-8">
      <h1 className="text-2xl font-bold">This page stopped working</h1>
      <p className="mt-2 mb-5 text-muted-foreground">Nothing you saved is lost. Reload to try again.</p>
      <div className="flex gap-2">
        <Button onClick={() => window.location.reload()}>Reload</Button>
        <Button variant="outline" asChild><a href="/">Go to today</a></Button>
      </div>
    </div>
  )
}
