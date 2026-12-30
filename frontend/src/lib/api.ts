import {
  QueryClient,
  keepPreviousData,
  useMutation,
  useQuery,
  type UseQueryResult,
} from '@tanstack/react-query'
import { toast } from 'sonner'
import type { Me, Options, Site } from './types'

export class ApiError extends Error {
  status: number
  fields: Record<string, string>
  constructor(status: number, detail: string, fields: Record<string, string> = {}) {
    super(detail)
    this.status = status
    this.fields = fields
  }
}

export type Params = Record<string, string | number | boolean | null | undefined>

export function url(path: string, params?: Params) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params ?? {}))
    if (value !== undefined && value !== null && value !== '') query.set(key, String(value))
  const text = query.toString()
  return `/api${path}${text ? `?${text}` : ''}`
}

async function request(address: string, init: RequestInit = {}): Promise<Response> {
  let response: Response
  try {
    response = await fetch(address, {
      ...init,
      credentials: 'same-origin',
      headers: { 'X-Requested-With': 'sms', ...init.headers },
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, 'Could not reach the school server. Check your connection and try again.')
  }
  if (response.ok) return response
  const body = await response.json().catch(() => null)
  if (response.status === 401 && !address.startsWith('/api/auth/login')) {
    queryClient.setQueryData(['/auth/me', undefined], null)
  }
  if (body?.fields?.password === 'change_required') {
    void queryClient.invalidateQueries({ queryKey: ['/auth/me'] })
  }
  throw new ApiError(
    response.status,
    typeof body?.detail === 'string' ? body.detail : 'The server is not responding. Try again.',
    body?.fields ?? {},
  )
}

async function read<T>(response: Response): Promise<T> {
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T)
}

export async function send<T = unknown>(
  method: 'POST' | 'PUT' | 'DELETE',
  path: string,
  body?: unknown,
): Promise<T> {
  const form = body instanceof FormData
  return read<T>(
    await request(`/api${path}`, {
      method,
      body: body === undefined ? undefined : form ? body : JSON.stringify(body),
      headers: body === undefined || form ? {} : { 'Content-Type': 'application/json' },
    }),
  )
}

export async function download(path: string, params?: Params) {
  try {
    const response = await request(url(path, params))
    const name = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1]
    const link = document.createElement('a')
    link.href = URL.createObjectURL(await response.blob())
    link.download = name ?? 'download'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 10_000)
  } catch (error) {
    toast.error(message(error))
  }
}

/** What to tell the person. Outside a form there are no highlighted fields, so say what was wrong. */
export function message(error: unknown): string {
  if (error instanceof ApiError && error.status === 422) {
    const texts = Object.values(error.fields)
    if (texts.length) return texts.slice(0, 3).join(' ')
  }
  return error instanceof Error ? error.message : 'Something went wrong. Try again.'
}

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: (count, error) =>
        count < 2 && (!(error instanceof ApiError) || error.status === 0 || error.status >= 502),
    },
  },
})

export function useGet<T>(
  path: string | null,
  params?: Params,
  options: { keep?: boolean; staleTime?: number } = {},
): UseQueryResult<T, Error> {
  return useQuery<T, Error>({
    queryKey: [path, params],
    queryFn: async ({ signal }) => read<T>(await request(url(path!, params), { signal })),
    enabled: path !== null,
    placeholderData: options.keep ? (keepPreviousData as never) : undefined,
    ...(options.staleTime === undefined ? {} : { staleTime: options.staleTime }),
  })
}

/** Runs a change, confirms it with a toast and refreshes whatever is on screen. */
export function useSend<Input = void, Output = unknown>(
  run: (input: Input) => Promise<Output>,
  options: {
    done?: string | ((output: Output, input: Input) => string)
    onDone?: (output: Output, input: Input) => void
    /** Leave errors to the form that shows them. */
    quiet?: boolean
  } = {},
) {
  return useMutation<Output, Error, Input>({
    mutationFn: run,
    onSuccess: async (output, input) => {
      if (options.done)
        toast.success(typeof options.done === 'string' ? options.done : options.done(output, input))
      options.onDone?.(output, input)
      await queryClient.invalidateQueries()
    },
    onError: (error) => {
      if (!options.quiet) toast.error(message(error))
    },
  })
}

/** Who is signed in; null means nobody. */
export const useMe = () =>
  useQuery<Me | null, Error>({
    queryKey: ['/auth/me', undefined],
    queryFn: async ({ signal }) => {
      try {
        return await read<Me>(await request('/api/auth/me', { signal }))
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }
    },
    staleTime: 60_000,
  })

/** The signed-in person. Only for pages inside the signed-in area. */
export function useUser(): Me {
  const { data } = useMe()
  if (!data) throw new Error('No one is signed in')
  return data
}

export const useSite = () =>
  useGet<Site>('/auth/site', undefined, { staleTime: Infinity }).data ?? {
    school_name: 'Student Management System',
    currency: '',
    timezone: 'UTC',
  }

export const useOptions = (enabled = true) =>
  useGet<Options>(enabled ? '/options' : null, undefined, { staleTime: 30_000 })
