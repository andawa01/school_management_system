/** Helpers for server-side paged lists. */

export const PAGE_SIZE = 20

/**
 * Read the total row count from the X-Total-Count header.
 * Falls back to the number of rows when the header is missing.
 */
export function totalFromResponse(response: Response, rows: unknown[]): number {
  const raw = response.headers.get('x-total-count')
  const value = raw === null ? Number.NaN : Number(raw)
  return Number.isFinite(value) ? value : rows.length
}

/** Number of pages for a total row count. Always at least 1. */
export function pageCountOf(total: number, pageSize: number = PAGE_SIZE): number {
  return Math.max(1, Math.ceil(total / pageSize))
}
