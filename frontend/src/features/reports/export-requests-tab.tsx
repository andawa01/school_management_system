import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Download, LoaderCircle, Plus, RefreshCw } from 'lucide-react'
import { toast } from 'sonner'

import { apiDownload, getErrorMessage } from '@/api/client'
import { pageCountOf } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { formatDateTime } from '@/lib/format'

import { ExportStatusBadge } from './report-badges'
import { ReportExportDialog } from './report-export-dialog'
import { useReportExports } from './report-lookups'
import { exportFilename, reportTypeLabel } from './report-rules'

type ReportExport = NonNullable<
  ReturnType<typeof useReportExports>['data']
>['items'][number]

function isExpired(row: ReportExport): boolean {
  return Boolean(row.expires_at && new Date(row.expires_at).getTime() <= Date.now())
}

export function ExportRequestsTab() {
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const exportsQuery = useReportExports({ search, page })
  const rows = exportsQuery.data?.items ?? []
  const pageCount = pageCountOf(exportsQuery.data?.total ?? 0)
  const [createOpen, setCreateOpen] = useState(false)

  const downloadMutation = useMutation({
    mutationFn: async (row: ReportExport) => {
      await apiDownload(
        `/api/v1/report-exports/${row.id}/download`,
        exportFilename(row.report_type, row.file_format, row.id),
      )
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<ReportExport>[] = [
    {
      key: 'report_type',
      header: 'Report',
      cell: (row) => (
        <span className="font-medium">{reportTypeLabel(row.report_type)}</span>
      ),
    },
    {
      key: 'file_format',
      header: 'Format',
      cell: (row) => row.file_format,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (row) => (
        <div className="space-y-1">
          <ExportStatusBadge status={row.status} />
          {row.error_message ? (
            <p className="max-w-56 whitespace-normal text-xs text-destructive">
              {row.error_message}
            </p>
          ) : null}
        </div>
      ),
    },
    {
      key: 'requested_at',
      header: 'Requested',
      cell: (row) => formatDateTime(row.requested_at),
    },
    {
      key: 'completed_at',
      header: 'Completed',
      cell: (row) => formatDateTime(row.completed_at),
    },
    {
      key: 'expires_at',
      header: 'Expires',
      cell: (row) => formatDateTime(row.expires_at),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (row) => {
        if (row.status !== 'COMPLETED') {
          return '—'
        }
        const expired = isExpired(row)
        return (
          <Button
            type="button"
            variant="outline"
            size="sm"
            aria-label={`Download ${reportTypeLabel(row.report_type)} export`}
            disabled={expired || downloadMutation.isPending}
            onClick={() => downloadMutation.mutate(row)}
          >
            {downloadMutation.isPending && downloadMutation.variables?.id === row.id ? (
              <LoaderCircle className="animate-spin" aria-hidden="true" />
            ) : (
              <Download aria-hidden="true" />
            )}
            {expired ? 'Expired' : 'Download'}
          </Button>
        )
      },
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Report exports</CardTitle>
        <CardDescription>
          Requested report files. Pending exports finish in the background, and files
          expire after a set time.
        </CardDescription>
        <CardAction>
          <div className="flex gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void exportsQuery.refetch()}
              disabled={exportsQuery.isFetching}
            >
              <RefreshCw
                className={exportsQuery.isFetching ? 'animate-spin' : undefined}
                aria-hidden="true"
              />
              Refresh
            </Button>
            <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus aria-hidden="true" />
              New export
            </Button>
          </div>
        </CardAction>
      </CardHeader>
      <CardContent className="space-y-4">
        <SearchForm
          value={searchInput}
          onChange={setSearchInput}
          onSubmit={() => {
            setSearch(searchInput.trim())
            setPage(1)
          }}
          placeholder="Search the report type or format"
          ariaLabel="Search report exports"
        />
        <DataTable
          columns={columns}
          rows={rows}
          getRowId={(row) => row.id}
          isLoading={exportsQuery.isLoading}
          error={exportsQuery.error ? getErrorMessage(exportsQuery.error) : null}
          emptyMessage="No report exports yet."
          caption="Report exports"
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {createOpen ? (
        <ReportExportDialog
          open
          onOpenChange={(open) => {
            if (!open) {
              setCreateOpen(false)
            }
          }}
        />
      ) : null}
    </Card>
  )
}
