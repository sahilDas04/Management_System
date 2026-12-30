import { useEffect } from 'react'
import { useBlocker } from 'react-router'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'

/** Stops half-finished registers and marks from being lost by a stray click. */
export function Unsaved({ when }: { when: boolean }) {
  const blocker = useBlocker(when)
  useEffect(() => {
    if (!when) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [when])
  if (blocker.state !== 'blocked') return null
  return (
    <Dialog open onOpenChange={(open) => !open && blocker.reset()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle className="font-bold">Leave without saving?</DialogTitle>
          <DialogDescription>What you have entered on this page is not saved yet.</DialogDescription>
        </DialogHeader>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => blocker.reset()}>Stay here</Button>
          <Button variant="destructive" onClick={() => blocker.proceed()}>Leave</Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}
