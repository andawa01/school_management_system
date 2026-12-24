import type { ReactNode } from 'react'

import { PAGE_SIZE } from '@/api/pagination'
import { DataTable as SharedDataTable } from '@/components/shared/DataTable'

export interface DataTableColumn<T> {
  key: string
  header: ReactNode
  cell: (row: T) => ReactNode
  className?: string
  align?: 'left' | 'right' | 'center'
  sortable?: boolean
}

export interface DataTableProps<T> {
  columns: DataTableColumn<T>[]
  rows: T[]
  getRowId: (row: T) => string
  isLoading?: boolean
  error?: string | null
  emptyMessage?: string
  caption?: string
  page?: number
  pageCount?: number
  onPageChange?: (page: number) => void
}

/**
 * Backward-compatible wrapper around the shared DataTable.
 * All record tables use the same visual shell and pagination footer.
 */
export function DataTable<T>({
  columns,
  rows,
  getRowId,
  isLoading = false,
  error = null,
  emptyMessage = 'No records found.',
  caption,
  page,
  pageCount,
  onPageChange,
}: DataTableProps<T>) {
  const hasPagination =
    page !== undefined && pageCount !== undefined && onPageChange !== undefined

  const totalItems = hasPagination
    ? (pageCount - 1) * PAGE_SIZE + (page === pageCount ? rows.length : PAGE_SIZE)
    : 0

  return (
    <SharedDataTable
      columns={columns.map((column) => ({
        key: column.key,
        header: column.header,
        render: column.cell,
        className: column.className,
        align: column.align,
      }))}
      data={rows}
      getRowId={getRowId}
      isLoading={isLoading}
      error={error}
      emptyMessage={emptyMessage}
      caption={caption}
      pagination={
        hasPagination
          ? {
              totalItems,
              page,
              pageSize: PAGE_SIZE,
              totalPages: Math.max(1, pageCount),
              onPageChange,
              itemLabel: 'records',
            }
          : undefined
      }
    />
  )
}
