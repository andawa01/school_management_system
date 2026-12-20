import createClient, { type Middleware } from 'openapi-fetch'

import type { paths } from './schema'

const API_BASE_URL = import.meta.env.VITE_API_URL ?? '/api/v1'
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

function isAuthEndpoint(url: string): boolean {
  try {
    const pathname = new URL(url, window.location.origin).pathname
    return pathname.startsWith('/api/v1/auth/')
  } catch {
    return false
  }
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
  async onResponse({ request, response }) {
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

    if (response.status === 401 && !isAuthEndpoint(request.url)) {
      window.dispatchEvent(new CustomEvent('auth:unauthorized'))
    }

    throw error
  },
}

export const api = createClient<paths>({
  baseUrl: API_BASE_URL,
  credentials: 'include',
})

api.use(csrfMiddleware)
api.use(errorMiddleware)

export type { paths }
