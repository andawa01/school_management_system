import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import { getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { pageCountOf } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { useAuth } from '@/features/auth/use-auth'
import { studentLabel, useStudentsList } from '@/features/enrollment/lookups'

import { AdjustmentRequestStatusBadge } from './finance-badges'
import { ReversalCreateDialog } from './reversal-create-dialog'
import { ReversalReviewDialog } from './reversal-review-dialog'
import { usePayments } from './finance-lookups'
import { usePagedAdjustmentRequests } from './finance-paged-lookups'
import { formatAdjustmentRequestType } from './finance-rules'
import { formatDateTime } from '@/lib/format'

type AdjustmentRequest = components['schemas']['PaymentAdjustmentRequestResponse']

const REQUEST_TYPES = ['REVERSAL', 'WRITEOFF', 'REBATE', 'CREDIT']
const STATUSES = ['PENDING', 'APPROVED', 'REJECTED', 'PROCESSED', 'CANCELLED']

export function ReversalsTab() {
  const { user } = useAuth()
  const canReview = user?.permissions.includes('finance.refund.approve') ?? false
  const canCreateReversal =
    user?.permissions.includes('finance.payment.allocate') ?? false
  const [requestType, setRequestType] = useState('REVERSAL')
  const [status, setStatus] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [reviewing, setReviewing] = useState<AdjustmentRequest | null>(null)
  const [creating, setCreating] = useState<AdjustmentRequest | null>(null)

  const requestsQuery = usePagedAdjustmentRequests({
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    requestType: requestType as any,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    status: status as any,
    search,
    page,
  })
  const pageCount = pageCountOf(requestsQuery.data?.total ?? 0)
  const paymentsQuery = usePayments({})
  const studentsQuery = useStudentsList()

  const paymentsById = useMemo(
    () => new Map((paymentsQuery.data ?? []).map((p) => [p.id, p])),
    [paymentsQuery.data],
  )

  const columns: DataTableColumn<AdjustmentRequest>[] = [
    {
      key: 'type',
      header: 'Type',
      cell: (request) => formatAdjustmentRequestType(request.request_type),
    },
    {
      key: 'payment',
      header: 'Payment',
      cell: (request) => {
        const payment = paymentsById.get(request.payment_id)
        return payment ? (
          <Link
            to={`/app/finance/payments/${payment.id}`}
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            {payment.payment_reference}
          </Link>
        ) : (
          request.payment_id
        )
      },
    },
    {
      key: 'student',
      header: 'Student',
      cell: (request) => {
        const payment = paymentsById.get(request.payment_id)
        return payment ? studentLabel(studentsQuery.data, payment.student_id) : '—'
      },
    },
    {
      key: 'reason',
      header: 'Reason',
      className: 'whitespace-normal',
      cell: (request) => request.reason,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (request) => <AdjustmentRequestStatusBadge status={request.status} />,
    },
    {
      key: 'review',
      header: 'Review comment',
      className: 'whitespace-normal',
      cell: (request) => request.review_comment ?? '—',
    },
    {
      key: 'created',
      header: 'Requested',
      cell: (request) => formatDateTime(request.created_at),
    },
    {
      key: 'actions',
      header: 'Actions',
      cell: (request) => {
        const canReviewThis =
          canReview && request.status === 'PENDING' && user?.id !== request.requested_by
        const canCreateThis =
          canCreateReversal &&
          request.status === 'APPROVED' &&
          request.request_type === 'REVERSAL'
        if (!canReviewThis && !canCreateThis) {
          return '—'
        }
        return (
          <div className="flex flex-wrap gap-2">
            {canReviewThis ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setReviewing(request)}
              >
                Review
              </Button>
            ) : null}
            {canCreateThis ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setCreating(request)}
              >
                Create reversal
              </Button>
            ) : null}
          </div>
        )
      },
    },
  ]

  return (
    <div className="space-y-4">
      <PageHeader
        title="Adjustment requests"
        description="Review, approve and create reversal requests."
      />

      <Card>
        <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <label htmlFor="reversal-status" className="text-sm font-medium">
            Status
          </label>
          <Select
            id="reversal-status"
            className="sm:w-48"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All</option>
            {STATUSES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </Select>

          <label htmlFor="reversal-type" className="text-sm font-medium">
            Type
          </label>
          <Select
            id="reversal-type"
            className="sm:w-48"
            value={requestType}
            onChange={(event) => {
              setRequestType(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All</option>
            {REQUEST_TYPES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </Select>
        </CardContent>
      </Card>

      <SearchForm
        value={searchInput}
        onChange={setSearchInput}
        onSubmit={() => {
          setSearch(searchInput.trim())
          setPage(1)
        }}
        placeholder="Search the reason"
        ariaLabel="Search adjustment requests"
      />

      <DataTable
        columns={columns}
        rows={requestsQuery.data?.items ?? []}
        getRowId={(request) => request.id}
        isLoading={requestsQuery.isLoading}
        error={requestsQuery.error ? getErrorMessage(requestsQuery.error) : null}
        emptyMessage="No adjustment requests found."
        caption="Adjustment requests"
        page={page}
        pageCount={pageCount}
        onPageChange={setPage}
      />

      {reviewing ? (
        <ReversalReviewDialog
          request={reviewing}
          open
          onOpenChange={(open) => {
            if (!open) setReviewing(null)
          }}
        />
      ) : null}

      {creating ? (
        <ReversalCreateDialog
          request={creating}
          open
          onOpenChange={(open) => {
            if (!open) setCreating(null)
          }}
        />
      ) : null}
    </div>
  )
}
