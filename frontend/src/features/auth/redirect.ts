export interface RedirectLocation {
  pathname?: string
  search?: string
  hash?: string
}

/** Return the local path saved by RequireAuth, or the fallback path. */
export function getRedirectTarget(state: unknown, fallback = '/app/dashboard'): string {
  const from = (state as { from?: RedirectLocation } | null)?.from
  if (!from || typeof from.pathname !== 'string') {
    return fallback
  }
  if (!from.pathname.startsWith('/') || from.pathname.startsWith('//')) {
    return fallback
  }
  const search = typeof from.search === 'string' ? from.search : ''
  const hash = typeof from.hash === 'string' ? from.hash : ''
  return `${from.pathname}${search}${hash}`
}
