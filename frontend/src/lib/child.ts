import { useSyncExternalStore } from 'react'
import { useUser } from './api'

let chosen: number | null = null
const listeners = new Set<() => void>()

/** Which child a parent is looking at. Students only ever have themselves. */
export function useChild() {
  const { students } = useUser()
  const id = useSyncExternalStore((listener) => {
    listeners.add(listener)
    return () => listeners.delete(listener)
  }, () => chosen)
  return {
    child: students.find((s) => s.id === id) ?? students[0] ?? null,
    choose: (next: number) => {
      chosen = next
      listeners.forEach((listener) => listener())
    },
  }
}
