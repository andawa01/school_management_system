import { useState, type ReactNode } from 'react'
import { ChevronDown, ChevronLeft, ChevronRight, Filter, Plus, Search } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

export interface SharedDataTableColumn<T> {
  key: string
  header: ReactNode
  render?: (row: T) => ReactNode
  className?: string
  align?: 'left' | 'right' | 'center'
  sortable?: boolean
}

export interface SharedFilterConfig {
  key: string
  label: string
  options: { value: string; label: string }[]
  value: string
  onChange: (value: string) => void
}

export interface SharedPagination {
  totalItems: number
  page: number
  pageSize: number
  totalPages: number
  onPageChange: (page: number) => void
  itemLabel: string
}

export interface SharedDataTableProps<T> {
  columns: SharedDataTableColumn<T>[]
  data: T[]
  getRowId?: (row: T) => string
  searchPlaceholder?: string
  searchValue?: string
  onSearchChange?: (value: string) => void
  onSearchSubmit?: (value: string) => void
  filters?: SharedFilterConfig[]
  extraFilterButton?: { label: string; icon?: LucideIcon; onClick: () => void }
  primaryAction?: { label: string; icon?: LucideIcon; onClick: () => void }
  pagination?: SharedPagination
  emptyState?: ReactNode
  accentColor?: 'blue' | 'emerald'
  caption?: string
  isLoading?: boolean
  error?: string | null
  emptyMessage?: string
}

const ACCENTS = {
  blue: {
    activeText: 'text-blue-600',
    activeBg: 'bg-blue-600 text-white border-blue-600',
    focus: 'focus:border-blue-400 focus:ring-blue-500/20',
  },
  emerald: {
    activeText: 'text-emerald-700',
    activeBg: 'bg-emerald-700 text-white border-emerald-700',
    focus: 'focus:border-emerald-500 focus:ring-emerald-500/20',
  },
} as const

function alignClass(align?: 'left' | 'right' | 'center') {
  if (align === 'right') return 'text-right'
  if (align === 'center') return 'text-center'
  return 'text-left'
}

function pageList(current: number, total: number): (number | 'ellipsis')[] {
  if (total <= 7) {
    return Array.from({ length: total }, (_, index) => index + 1)
  }
  const pages: (number | 'ellipsis')[] = [1]
  const start = Math.max(2, current - 1)
  const end = Math.min(total - 1, current + 1)
  if (start > 2) pages.push('ellipsis')
  for (let page = start; page <= end; page += 1) pages.push(page)
  if (end < total - 1) pages.push('ellipsis')
  pages.push(total)
  return pages
}

const pageButtonClass =
  'inline-flex h-8 min-w-8 items-center justify-center rounded-md border border-slate-200 bg-white px-2 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40'

export function DataTable<T>({
  columns,
  data,
  getRowId,
  searchPlaceholder,
  searchValue,
  onSearchChange,
  onSearchSubmit,
  filters = [],
  extraFilterButton,
  primaryAction,
  pagination,
  emptyState,
  accentColor = 'blue',
  caption,
  isLoading = false,
  error = null,
  emptyMessage = 'No records found.',
}: SharedDataTableProps<T>) {
  const accent = ACCENTS[accentColor]
  const [internalSearch, setInternalSearch] = useState('')
  const searchText = searchValue ?? internalSearch
  const setSearchText = onSearchChange ?? setInternalSearch
  const hasSearch = searchPlaceholder !== undefined
  const hasToolbar =
    hasSearch || filters.length > 0 || Boolean(extraFilterButton) || Boolean(primaryAction)

  const FilterIcon = extraFilterButton?.icon ?? Filter
  const ActionIcon = primaryAction?.icon ?? Plus

  const showEmptyState = !isLoading && data.length === 0 && Boolean(emptyState)
  const showPagination = Boolean(pagination) && !isLoading && !showEmptyState

  const start = pagination
    ? pagination.totalItems === 0
      ? 0
      : (pagination.page - 1) * pagination.pageSize + 1
    : 0
  const end = pagination ? Math.min(pagination.totalItems, start + data.length - 1) : 0

  return (
    <div className="space-y-3">
      {error ? (
        <Alert variant="destructive">
          <AlertTitle>Could not load data</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        {hasToolbar ? (
          <div className="flex flex-col gap-3 border-b border-slate-200 p-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex flex-1 flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
              {hasSearch ? (
                <form
                  className="relative w-full sm:max-w-xs"
                  onSubmit={(event) => {
                    event.preventDefault()
                    onSearchSubmit?.(searchText.trim())
                  }}
                >
                  <Search
                    className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                    aria-hidden="true"
                  />
                  <input
                    type="search"
                    aria-label={searchPlaceholder}
                    placeholder={searchPlaceholder}
                    value={searchText}
                    onChange={(event) => setSearchText(event.target.value)}
                    className={cn(
                      'h-9 w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-sm text-slate-700 placeholder:text-slate-400 focus:outline-none focus:ring-2',
                      accent.focus,
                    )}
                  />
                </form>
              ) : null}

              {filters.map((filter) => (
                <div key={filter.key} className="relative w-full sm:w-auto">
                  <select
                    aria-label={filter.label}
                    value={filter.value}
                    onChange={(event) => filter.onChange(event.target.value)}
                    className={cn(
                      'h-9 w-full appearance-none rounded-lg border border-slate-200 bg-white pl-3 pr-8 text-sm font-medium text-slate-600 focus:outline-none focus:ring-2 sm:w-auto sm:min-w-36',
                      accent.focus,
                    )}
                  >
                    <option value="">{filter.label}</option>
                    {filter.options.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                  <ChevronDown
                    className="pointer-events-none absolute right-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400"
                    aria-hidden="true"
                  />
                </div>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {extraFilterButton ? (
                <button
                  type="button"
                  onClick={extraFilterButton.onClick}
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-50"
                >
                  <FilterIcon className="h-4 w-4" aria-hidden="true" />
                  {extraFilterButton.label}
                </button>
              ) : null}
              {primaryAction ? (
                <button
                  type="button"
                  onClick={primaryAction.onClick}
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 text-sm font-medium text-white shadow-sm transition-colors hover:bg-blue-700"
                >
                  <ActionIcon className="h-4 w-4" aria-hidden="true" />
                  {primaryAction.label}
                </button>
              ) : null}
            </div>
          </div>
        ) : null}

        {showEmptyState ? (
          <div className="px-4 py-8">{emptyState}</div>
        ) : (
          <div className="relative w-full overflow-x-auto">
            <table className="w-full caption-bottom text-sm">
              {caption ? <caption className="sr-only">{caption}</caption> : null}
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/80">
                  {columns.map((column) => (
                    <th
                      key={column.key}
                      scope="col"
                      className={cn(
                        'h-11 whitespace-nowrap px-4 text-xs font-semibold text-slate-600',
                        alignClass(column.align),
                        column.className,
                      )}
                    >
                      {column.header}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {isLoading ? (
                  Array.from({ length: 5 }, (_, rowIndex) => (
                    <tr key={`skeleton-${rowIndex}`}>
                      {columns.map((column) => (
                        <td key={column.key} className="px-4 py-3.5">
                          <Skeleton className="h-4 w-full max-w-40" />
                        </td>
                      ))}
                    </tr>
                  ))
                ) : data.length === 0 ? (
                  <tr>
                    <td
                      colSpan={columns.length}
                      className="h-24 px-4 py-3.5 text-center text-sm text-slate-500"
                    >
                      {emptyMessage}
                    </td>
                  </tr>
                ) : (
                  data.map((row, rowIndex) => (
                    <tr
                      key={getRowId ? getRowId(row) : String(rowIndex)}
                      className="transition-colors hover:bg-slate-50/60"
                    >
                      {columns.map((column) => (
                        <td
                          key={column.key}
                          className={cn(
                            'whitespace-nowrap px-4 py-3.5 text-sm text-slate-700',
                            alignClass(column.align),
                            column.className,
                          )}
                        >
                          {column.render ? column.render(row) : null}
                        </td>
                      ))}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {showPagination && pagination ? (
          <div className="flex flex-col gap-3 border-t border-slate-200 bg-white px-4 py-3.5 text-xs sm:flex-row sm:items-center sm:justify-between">
            <p className="text-slate-500">
              Showing{' '}
              <span className="font-medium text-slate-700">
                {start}–{end}
              </span>{' '}
              of <span className="font-medium text-slate-700">{pagination.totalItems}</span>{' '}
              {pagination.itemLabel}
            </p>
            <nav aria-label="Pagination" className="flex items-center gap-1">
              <button
                type="button"
                className={pageButtonClass}
                aria-label="Previous page"
                onClick={() => pagination.onPageChange(pagination.page - 1)}
                disabled={pagination.page <= 1}
              >
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              </button>
              {pageList(pagination.page, Math.max(1, pagination.totalPages)).map((item, index) =>
                item === 'ellipsis' ? (
                  <span
                    key={`ellipsis-${index}`}
                    className="px-1 text-slate-400"
                    aria-hidden="true"
                  >
                    ...
                  </span>
                ) : (
                  <button
                    key={item}
                    type="button"
                    aria-current={item === pagination.page ? 'page' : undefined}
                    onClick={() => pagination.onPageChange(item)}
                    className={cn(
                      pageButtonClass,
                      item === pagination.page && accent.activeBg,
                    )}
                  >
                    {item}
                  </button>
                ),
              )}
              <button
                type="button"
                className={pageButtonClass}
                aria-label="Next page"
                onClick={() => pagination.onPageChange(pagination.page + 1)}
                disabled={pagination.page >= pagination.totalPages}
              >
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              </button>
            </nav>
          </div>
        ) : null}
      </div>
    </div>
  )
}
