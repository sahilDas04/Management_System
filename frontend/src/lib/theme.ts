import { useSyncExternalStore } from 'react'

export type Theme = 'light' | 'dark'
const KEY = 'theme'
const system = window.matchMedia('(prefers-color-scheme: dark)')
const listeners = new Set<() => void>()

function saved(): Theme | null {
  try {
    const value = localStorage.getItem(KEY)
    return value === 'light' || value === 'dark' ? value : null
  } catch {
    return null // storage can be blocked; follow the system instead
  }
}

let chosen = saved()
const current = (): Theme => chosen ?? (system.matches ? 'dark' : 'light')

function apply() {
  document.documentElement.classList.toggle('dark', current() === 'dark')
  listeners.forEach((listener) => listener())
}

export function setTheme(theme: Theme) {
  chosen = theme
  try {
    localStorage.setItem(KEY, theme)
  } catch {
    // Only this visit remembers it.
  }
  apply()
}

system.addEventListener('change', apply)
apply()

export const useTheme = () =>
  useSyncExternalStore((listener) => {
    listeners.add(listener)
    return () => listeners.delete(listener)
  }, current)
