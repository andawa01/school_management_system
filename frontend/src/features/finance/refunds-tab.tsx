import { useMemo, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { PAGE_SIZE, pageCountOf } from '@/api/pagination'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { PageHeader } from '@/components/page-header'
import {
  DataTable,
  type SharedDataTableColumn,
} from '@/components/shared/DataTable'
import { RowActions } from '@/components/shared/RowActions'
import { StatusBadge } from '@/components/shared/StatusBadge'
import { useAuth } from '@/features/auth/use-auth'
import { studentLabel, useStudentsList } from '@/features/enrollment/lookups'

import { RefundReviewDialog } from './refund-review-dialog'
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
  const total = refundsQuery.data?.total ?? 0
  const pageCount = pageCountOf(total)
  const paymentsQuery = usePayments({})
  const studentsQuery = useStudentsList()

  const paymentsById = useMemo(
    () => new Map((paymentsQuery.data ?? []).map((payment) => [payment.id, payment])),
    [paymentsQuery.data],
  )

  const columns: SharedDataTableColumn<Refund>[] = [
    {
      key: 'reference',
      header: 'Refund reference',
      render: (refund) => (
        <span className="font-medium text-slate-900">{refund.refund_reference}</span>
      ),
    },
    {
      key: 'payment',
      header: 'Payment',
      render: (refund) => {
        const payment = paymentsById.get(refund.payment_id)
        return payment ? (
          <Link
            to={`/app/finance/payments/${payment.id}`}
            className="font-medium text-brand-blue underline-offset-4 hover:underline"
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
      render: (refund) => {
        const payment = paymentsById.get(refund.payment_id)
        return payment ? studentLabel(studentsQuery.data, payment.student_id) : '—'
      },
    },
    {
      key: 'amount',
      header: 'Amount',
      align: 'right',
      render: (refund) => (
        <span className="font-medium text-slate-900">
          {formatMoney(refund.amount, currency)}
        </span>
      ),
    },
    {
      key: 'reason',
      header: 'Reason',
      className: 'whitespace-normal',
      render: (refund) => refund.reason,
    },
    {
      key: 'status',
      header: 'Status',
      render: (refund) => (
        <StatusBadge
          status={refund.status}
          label={refund.status.charAt(0) + refund.status.slice(1).toLowerCase()}
        />
      ),
    },
    {
      key: 'requested',
      header: 'Requested',
      render: (refund) => formatDateTime(refund.created_at),
    },
    {
      key: 'processed',
      header: 'Processed',
      render: (refund) => formatDateTime(refund.processed_at),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      align: 'right',
      render: (refund) => {
        const canReviewThis =
          canReview && refund.status === 'PENDING' && user?.id !== refund.requested_by
        const canProcessThis = canReview && refund.status === 'APPROVED'
        return (
          <div className="flex items-center justify-end gap-1.5">
            {canReviewThis ? (
              <button
                type="button"
                onClick={() => setReviewing(refund)}
                className="h-7 rounded-md border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-50"
              >
                Review
              </button>
            ) : null}
            {canProcessThis ? (
              <button
                type="button"
                onClick={() => setProcessing(refund)}
                className="h-7 rounded-md bg-brand-blue px-2.5 text-xs font-medium text-white transition-colors hover:bg-brand-navy"
              >
                Process
              </button>
            ) : null}
            <RowActions
              readOnly
              onView={() => {
                if (canReviewThis) {
                  setReviewing(refund)
                }
              }}
              viewLabel={`View refund ${refund.refund_reference}`}
            />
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

      <DataTable
        columns={columns}
        data={refundsQuery.data?.items ?? []}
        getRowId={(refund) => refund.id}
        isLoading={refundsQuery.isLoading}
        error={refundsQuery.error ? getErrorMessage(refundsQuery.error) : null}
        searchPlaceholder="Search by reference or reason"
        searchValue={searchInput}
        onSearchChange={setSearchInput}
        onSearchSubmit={(value) => {
          setSearch(value)
          setPage(1)
        }}
        filters={[
          {
            key: 'status',
            label: 'All statuses',
            options: STATUSES.map((item) => ({
              value: item,
              label: item.charAt(0) + item.slice(1).toLowerCase(),
            })),
            value: status,
            onChange: (value) => {
              setStatus(value)
              setPage(1)
            },
          },
        ]}
        extraFilterButton={
          status || search
            ? {
                label: 'Clear filters',
                onClick: () => {
                  setStatus('')
                  setSearchInput('')
                  setSearch('')
                  setPage(1)
                },
              }
            : undefined
        }
        pagination={{
          totalItems: total,
          page,
          pageSize: PAGE_SIZE,
          totalPages: pageCount,
          onPageChange: setPage,
          itemLabel: 'refunds',
        }}
        emptyMessage="No refunds found."
        caption="Refunds"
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
