import createClient, { type Middleware } from 'openapi-fetch'

import type { paths } from './schema'

const API_PATH_PREFIX = '/api/v1'
// Generated OpenAPI paths already start with /api/v1. VITE_API_URL may be
// either an origin or an origin with the /api/v1 suffix.
const configuredApiUrl = (import.meta.env.VITE_API_URL ?? API_PATH_PREFIX).replace(
  /\/$/,
  '',
)
const API_ORIGIN = configuredApiUrl.endsWith(API_PATH_PREFIX)
  ? configuredApiUrl.slice(0, -API_PATH_PREFIX.length)
  : configuredApiUrl
const REFRESH_URL = `${API_ORIGIN}${API_PATH_PREFIX}/auth/refresh`
const CSRF_COOKIE_NAME = 'csrf_token'
const CSRF_HEADER_NAME = 'X-CSRF-Token'
const UNSAFE_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

export interface ValidationIssue {
  loc?: (string | number)[]
  msg?: string
  type?: string
}

export interface ProblemDetails {
  type?: string
  title?: string
  status?: number
  detail?: string
  instance?: string
  errors?: ValidationIssue[]
}

export class ApiError extends Error {
  readonly status: number
  readonly title: string
  readonly detail: string
  readonly type: string
  readonly instance?: string
  readonly errors: ValidationIssue[]

  constructor(status: number, problem: ProblemDetails) {
    const title = problem.title ?? 'Request failed'
    const detail = problem.detail ?? title
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.title = title
    this.detail = detail
    this.type = problem.type ?? 'about:blank'
    this.instance = problem.instance
    this.errors = problem.errors ?? []
  }

  get isUnauthorized() {
    return this.status === 401
  }

  get isForbidden() {
    return this.status === 403
  }

  get isValidation() {
    return this.status === 422
  }
}

function readCookie(name: string): string | null {
  if (typeof document === 'undefined') {
    return null
  }
  const prefix = `${name}=`
  const row = document.cookie.split('; ').find((entry) => entry.startsWith(prefix))
  return row ? decodeURIComponent(row.slice(prefix.length)) : null
}

export function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.errors.length > 0) {
      const issues = error.errors
        .map((issue) => {
          const field = issue.loc
            ?.filter((part) => part !== 'body')
            .map(String)
            .join('.')
          return field
            ? `${field}: ${issue.msg ?? 'is invalid'}`
            : (issue.msg ?? 'is invalid')
        })
        .join('; ')
      return issues || error.detail
    }
    return error.detail
  }
  if (error instanceof Error) {
    return error.message
  }
  return 'An unexpected error occurred.'
}

// Auth endpoints that must not trigger a refresh-and-retry on 401.
// A 401 from these endpoints is a real login or validation failure.
const NO_REFRESH_AUTH_PATHS = [
  '/auth/login',
  '/auth/refresh',
  '/auth/mfa/verify',
  '/auth/mfa/totp/start',
  '/auth/mfa/totp/confirm',
  '/auth/password-reset/request',
  '/auth/password-reset/confirm',
]

function isRefreshableRequest(request: Request): boolean {
  try {
    const pathname = new URL(request.url, window.location.origin).pathname
    const basePath = new URL(
      `${API_ORIGIN}${API_PATH_PREFIX}`,
      window.location.origin,
    ).pathname.replace(/\/$/, '')
    if (!pathname.startsWith(`${basePath}/`)) {
      return false
    }
    const relative = pathname.slice(basePath.length)
    return !NO_REFRESH_AUTH_PATHS.some(
      (path) => relative === path || relative.startsWith(`${path}/`),
    )
  } catch {
    return false
  }
}

export type RefreshResult = 'refreshed' | 'invalid' | 'error'

let refreshPromise: Promise<RefreshResult> | null = null

async function performRefresh(): Promise<RefreshResult> {
  try {
    const headers = new Headers()
    const csrfToken = readCookie(CSRF_COOKIE_NAME)
    if (csrfToken) {
      headers.set(CSRF_HEADER_NAME, csrfToken)
    }
    const response = await fetch(REFRESH_URL, {
      method: 'POST',
      credentials: 'include',
      headers,
    })
    if (response.ok) {
      return 'refreshed'
    }
    if (response.status === 401 || response.status === 403) {
      return 'invalid'
    }
    return 'error'
  } catch {
    return 'error'
  }
}

/** Rotate the refresh token. Concurrent calls share one refresh request. */
export function refreshSession(): Promise<RefreshResult> {
  if (!refreshPromise) {
    refreshPromise = performRefresh().finally(() => {
      refreshPromise = null
    })
  }
  return refreshPromise
}

const fetchWithRefresh: typeof fetch = async (input, init) => {
  const request = input instanceof Request ? input : new Request(input, init)
  const retryable = isRefreshableRequest(request)
  const retryRequest = retryable ? request.clone() : null

  const response = await fetch(request)

  if (response.status !== 401 || !retryRequest) {
    return response
  }

  const refreshResult = await refreshSession()

  if (refreshResult !== 'refreshed') {
    if (refreshResult === 'invalid') {
      window.dispatchEvent(new CustomEvent('auth:unauthorized'))
    }
    return response
  }

  const csrfToken = readCookie(CSRF_COOKIE_NAME)
  if (csrfToken && UNSAFE_METHODS.has(retryRequest.method.toUpperCase())) {
    retryRequest.headers.set(CSRF_HEADER_NAME, csrfToken)
  }

  const retryResponse = await fetch(retryRequest)
  if (retryResponse.status === 401) {
    window.dispatchEvent(new CustomEvent('auth:unauthorized'))
  }
  return retryResponse
}

const csrfMiddleware: Middleware = {
  onRequest({ request }) {
    if (UNSAFE_METHODS.has(request.method.toUpperCase())) {
      const token = readCookie(CSRF_COOKIE_NAME)
      if (token) {
        request.headers.set(CSRF_HEADER_NAME, token)
      }
    }
    return request
  },
}

const errorMiddleware: Middleware = {
  async onResponse({ response }) {
    if (response.ok) {
      return response
    }

    let problem: ProblemDetails = {}
    const contentType = response.headers.get('content-type') ?? ''
    if (contentType.includes('json')) {
      try {
        problem = (await response.clone().json()) as ProblemDetails
      } catch {
        problem = {}
      }
    }

    const error = new ApiError(response.status, {
      ...problem,
      title: problem.title ?? response.statusText,
    })

    // Session refresh and the unauthorized event are handled by fetchWithRefresh.
    throw error
  },
}

export const api = createClient<paths>({
  baseUrl: API_ORIGIN,
  credentials: 'include',
  fetch: fetchWithRefresh,
})

api.use(csrfMiddleware)
api.use(errorMiddleware)

async function toApiError(response: Response): Promise<ApiError> {
  let problem: ProblemDetails = {}
  const contentType = response.headers.get('content-type') ?? ''
  if (contentType.includes('json')) {
    try {
      problem = (await response.json()) as ProblemDetails
    } catch {
      problem = {}
    }
  }
  return new ApiError(response.status, {
    ...problem,
    title: problem.title ?? response.statusText,
  })
}

/** POST a multipart form with the CSRF header and session refresh. */
export async function apiUpload<T>(path: string, body: FormData): Promise<T> {
  const headers = new Headers()
  const csrfToken = readCookie(CSRF_COOKIE_NAME)
  if (csrfToken) {
    headers.set(CSRF_HEADER_NAME, csrfToken)
  }
  const response = await fetchWithRefresh(`${API_ORIGIN}${path}`, {
    method: 'POST',
    credentials: 'include',
    headers,
    body,
  })
  if (!response.ok) {
    throw await toApiError(response)
  }
  return (await response.json()) as T
}

/** Download a private file through the API and save it in the browser. */
export async function apiDownload(
  path: string,
  fallbackFilename: string,
): Promise<void> {
  const response = await fetchWithRefresh(`${API_ORIGIN}${path}`, {
    credentials: 'include',
  })
  if (!response.ok) {
    throw await toApiError(response)
  }
  const blob = await response.blob()
  const disposition = response.headers.get('content-disposition') ?? ''
  const match = /filename="?([^";]+)"?/i.exec(disposition)
  const filename = match?.[1] ?? fallbackFilename
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}

export type { paths }
