import { useMemo, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { pageCountOf } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { useAuth } from '@/features/auth/use-auth'
import { studentLabel, useStudentsList } from '@/features/enrollment/lookups'

import { RefundReviewDialog } from './refund-review-dialog'
import { RefundStatusBadge } from './finance-badges'
import { useCurrency, usePayments } from './finance-lookups'
import { usePagedRefunds } from './finance-paged-lookups'
import { formatMoney } from './finance-rules'
import { formatDateTime } from '@/lib/format'

type Refund = components['schemas']['RefundResponse']

const STATUSES = ['PENDING', 'APPROVED', 'REJECTED', 'PROCESSED', 'CANCELLED']

export function RefundsTab() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const currency = useCurrency()
  const canReview = user?.permissions.includes('finance.refund.approve') ?? false
  const [status, setStatus] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [reviewing, setReviewing] = useState<Refund | null>(null)
  const [processing, setProcessing] = useState<Refund | null>(null)

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const refundsQuery = usePagedRefunds({ status: status as any, search, page })
  const pageCount = pageCountOf(refundsQuery.data?.total ?? 0)
  const paymentsQuery = usePayments({})
  const studentsQuery = useStudentsList()

  const paymentsById = useMemo(
    () => new Map((paymentsQuery.data ?? []).map((payment) => [payment.id, payment])),
    [paymentsQuery.data],
  )

  const columns: DataTableColumn<Refund>[] = [
    {
      key: 'reference',
      header: 'Refund reference',
      cell: (refund) => refund.refund_reference,
    },
    {
      key: 'payment',
      header: 'Payment',
      cell: (refund) => {
        const payment = paymentsById.get(refund.payment_id)
        return payment ? (
          <Link
            to={`/app/finance/payments/${payment.id}`}
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            {payment.payment_reference}
          </Link>
        ) : (
          refund.payment_id
        )
      },
    },
    {
      key: 'student',
      header: 'Student',
      cell: (refund) => {
        const payment = paymentsById.get(refund.payment_id)
        return payment ? studentLabel(studentsQuery.data, payment.student_id) : '—'
      },
    },
    {
      key: 'amount',
      header: 'Amount',
      className: 'text-right',
      cell: (refund) => formatMoney(refund.amount, currency),
    },
    {
      key: 'reason',
      header: 'Reason',
      className: 'whitespace-normal',
      cell: (refund) => refund.reason,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (refund) => <RefundStatusBadge status={refund.status} />,
    },
    {
      key: 'requested',
      header: 'Requested',
      cell: (refund) => formatDateTime(refund.created_at),
    },
    {
      key: 'processed',
      header: 'Processed',
      cell: (refund) => formatDateTime(refund.processed_at),
    },
    {
      key: 'actions',
      header: 'Actions',
      cell: (refund) => {
        const canReviewThis =
          canReview && refund.status === 'PENDING' && user?.id !== refund.requested_by
        const canProcessThis = canReview && refund.status === 'APPROVED'
        if (!canReviewThis && !canProcessThis) {
          return '—'
        }
        return (
          <div className="flex flex-wrap gap-2">
            {canReviewThis ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setReviewing(refund)}
              >
                Review
              </Button>
            ) : null}
            {canProcessThis ? (
              <Button type="button" size="sm" onClick={() => setProcessing(refund)}>
                Process refund
              </Button>
            ) : null}
          </div>
        )
      },
    },
  ]

  const processRefundMutation = useMutation({
    mutationFn: async (refund: Refund) => {
      const { data } = await api.POST('/api/v1/refunds/{refund_id}/process', {
        params: { path: { refund_id: refund.id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Refund processed.')
      setProcessing(null)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <div className="space-y-4">
      <PageHeader
        title="Refunds"
        description="Review, approve and process refund requests."
      />

      <Card>
        <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <SearchForm
            value={searchInput}
            onChange={setSearchInput}
            onSubmit={() => {
              setSearch(searchInput.trim())
              setPage(1)
            }}
            placeholder="Search by reference or reason"
            ariaLabel="Search refunds"
          />
          <label htmlFor="refund-status" className="text-sm font-medium">
            Status
          </label>
          <Select
            id="refund-status"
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
        </CardContent>
      </Card>

      <DataTable
        columns={columns}
        rows={refundsQuery.data?.items ?? []}
        getRowId={(refund) => refund.id}
        isLoading={refundsQuery.isLoading}
        error={refundsQuery.error ? getErrorMessage(refundsQuery.error) : null}
        emptyMessage="No refunds found."
        caption="Refunds"
        page={page}
        pageCount={pageCount}
        onPageChange={setPage}
      />

      {reviewing ? (
        <RefundReviewDialog
          refund={reviewing}
          open
          onOpenChange={(open) => {
            if (!open) setReviewing(null)
          }}
        />
      ) : null}

      {processing ? (
        <ConfirmDialog
          open
          onOpenChange={(open) => {
            if (!open) setProcessing(null)
          }}
          title="Process refund"
          description={`Process refund ${processing.refund_reference} for ${formatMoney(processing.amount, currency)}? This credits the refund and updates allocations.`}
          confirmLabel="Process refund"
          onConfirm={() => {
            processRefundMutation.mutate(processing)
          }}
          isPending={processRefundMutation.isPending}
        />
      ) : null}
    </div>
  )
}
