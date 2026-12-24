import { useState, type ReactNode } from 'react'
import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Filter,
  Inbox,
  Plus,
  Search,
} from 'lucide-react'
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
    activeBg: 'border-brand-blue bg-brand-blue text-white shadow-sm',
    focus: 'focus:border-brand-blue focus:ring-brand-blue/20',
    hover: 'hover:border-brand-blue/40 hover:text-brand-blue',
  },
  emerald: {
    activeBg: 'border-brand-navy bg-brand-navy text-brand-cream shadow-sm',
    focus: 'focus:border-brand-blue focus:ring-brand-blue/20',
    hover: 'hover:border-brand-blue/40 hover:text-brand-blue',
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

const iconButtonClass =
  'inline-flex h-8 min-w-8 items-center justify-center rounded-lg border border-slate-200 bg-white px-2 text-xs font-medium text-slate-600 shadow-[0_1px_2px_rgba(15,23,42,0.04)] transition-colors hover:bg-slate-50 hover:text-slate-900 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-white disabled:hover:text-slate-600'

const skeletonWidths = ['w-28', 'w-40', 'w-24', 'w-32', 'w-36', 'w-20']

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
    hasSearch ||
    filters.length > 0 ||
    Boolean(extraFilterButton) ||
    Boolean(primaryAction)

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

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
        {hasToolbar ? (
          <div className="flex flex-col gap-3 border-b border-slate-200 bg-white p-4 lg:flex-row lg:items-center lg:justify-between">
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
                      'h-9 w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-sm text-slate-700 shadow-[0_1px_2px_rgba(15,23,42,0.04)] placeholder:text-slate-400 transition-colors focus:outline-none focus:ring-2',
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
                      'h-9 w-full cursor-pointer appearance-none rounded-lg border border-slate-200 bg-white pl-3 pr-8 text-sm font-medium text-slate-600 shadow-[0_1px_2px_rgba(15,23,42,0.04)] transition-colors hover:bg-slate-50 focus:outline-none focus:ring-2 sm:w-auto sm:min-w-36',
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
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 text-sm font-medium text-slate-600 shadow-[0_1px_2px_rgba(15,23,42,0.04)] transition-colors hover:bg-slate-50 hover:text-slate-900"
                >
                  <FilterIcon className="h-4 w-4" aria-hidden="true" />
                  {extraFilterButton.label}
                </button>
              ) : null}
              {primaryAction ? (
                <button
                  type="button"
                  onClick={primaryAction.onClick}
                  className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand-blue px-3.5 text-sm font-medium text-white shadow-sm transition-colors hover:bg-brand-navy"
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
            <table className="w-full caption-bottom border-collapse text-sm">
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
                      {columns.map((column, columnIndex) => (
                        <td
                          key={column.key}
                          className={cn('px-4 py-3.5', alignClass(column.align))}
                        >
                          <Skeleton
                            className={cn(
                              'h-4 max-w-full',
                              skeletonWidths[
                                (rowIndex + columnIndex) % skeletonWidths.length
                              ],
                              column.align === 'right' ? 'ml-auto' : '',
                            )}
                          />
                        </td>
                      ))}
                    </tr>
                  ))
                ) : data.length === 0 ? (
                  <tr>
                    <td colSpan={columns.length} className="px-4 py-12 text-center">
                      <div className="mx-auto flex max-w-sm flex-col items-center gap-2">
                        <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-100 text-slate-400">
                          <Inbox className="h-5 w-5" aria-hidden="true" />
                        </span>
                        <p className="text-sm font-medium text-slate-600">
                          {emptyMessage}
                        </p>
                        <p className="text-xs text-slate-400">
                          Try a different search or filter.
                        </p>
                      </div>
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
              <span className="font-semibold text-slate-700">
                {start}–{end}
              </span>{' '}
              of{' '}
              <span className="font-semibold text-slate-700">
                {pagination.totalItems}
              </span>{' '}
              {pagination.itemLabel}
            </p>
            <nav aria-label="Pagination" className="flex flex-wrap items-center gap-1">
              <button
                type="button"
                className={iconButtonClass}
                aria-label="Previous page"
                onClick={() => pagination.onPageChange(pagination.page - 1)}
                disabled={pagination.page <= 1}
              >
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              </button>
              {pageList(pagination.page, Math.max(1, pagination.totalPages)).map(
                (item, index) =>
                  item === 'ellipsis' ? (
                    <span
                      key={`ellipsis-${index}`}
                      className="px-1.5 text-slate-400"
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
                        iconButtonClass,
                        item === pagination.page ? accent.activeBg : accent.hover,
                      )}
                    >
                      {item}
                    </button>
                  ),
              )}
              <button
                type="button"
                className={iconButtonClass}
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
