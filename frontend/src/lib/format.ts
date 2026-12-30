import { useSite } from './api'

/** Dates arrive as YYYY-MM-DD. Reading them as local noon keeps them on the right day. */
export const toDate = (value: string) => new Date(`${value.slice(0, 10)}T12:00:00`)
export const toIso = (date: Date) =>
  `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`

const day = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
const short = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' })
const long = new Intl.DateTimeFormat('en-GB', {
  weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
})
const monthName = new Intl.DateTimeFormat('en-GB', { month: 'long', year: 'numeric' })
const moment = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
})

export const fmtDate = (value?: string | null) => (value ? day.format(toDate(value)) : 'Not set')
export const fmtShort = (value: string) => short.format(toDate(value))
export const fmtLong = (value: string) => long.format(toDate(value))
export const fmtMonth = (value: string) => monthName.format(toDate(`${value.slice(0, 7)}-01`))
export const fmtMoment = (value?: string | null) =>
  value ? moment.format(new Date(value)) : 'Never'
export const fmtRange = (start: string, end: string) =>
  start === end ? fmtDate(start) : `${fmtShort(start)} to ${fmtDate(end)}`

export const addDays = (value: string, count: number) => {
  const date = toDate(value)
  date.setDate(date.getDate() + count)
  return toIso(date)
}

/** Today at the school, wherever the person is reading from. */
export function useToday() {
  const { timezone } = useSite()
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit',
  }).format(new Date())
}

export function useMoney() {
  const { currency } = useSite()
  return (value: number | string) => {
    const amount = Number(value)
    const digits = Number.isInteger(amount) ? 0 : 2
    const text = Math.abs(amount).toLocaleString('en', {
      minimumFractionDigits: digits, maximumFractionDigits: digits,
    })
    return `${amount < 0 ? '-' : ''}${currency}${text}`
  }
}

export const plural = (count: number, one: string, many = `${one}s`) =>
  `${count.toLocaleString('en')} ${count === 1 ? one : many}`

export const sentence = (value: string) =>
  value.charAt(0).toUpperCase() + value.slice(1).toLowerCase().replaceAll('_', ' ')
