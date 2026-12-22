import { useState } from 'react'
import { ArrowLeft, Plus } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

import { getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { DetailItem, DetailList } from '@/components/detail-list'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { useAuth } from '@/features/auth/use-auth'
import { studentLabel, useStudentsList } from '@/features/enrollment/lookups'
import { formatDate, formatDateTime } from '@/lib/format'

import {
  PaymentAdjustmentRequestDialog,
  PaymentAllocationDialog,
  ReceiptDialog,
  RefundRequestDialog,
} from './payment-dialogs'
import { PaymentStatusBadge } from './finance-badges'
import {
  useCurrency,
  useInvoices,
  usePayment,
  useAdjustmentRequests,
  useRefunds,
} from './finance-lookups'
import { formatMoney } from './finance-rules'
import { AdjustmentRequestStatusBadge, RefundStatusBadge } from './finance-badges'
import { formatAdjustmentRequestType } from './finance-rules'

type PaymentAllocation = components['schemas']['PaymentAllocationResponse']
type Refund = components['schemas']['RefundResponse']
type AdjustmentRequest = components['schemas']['PaymentAdjustmentRequestResponse']

export function PaymentDetailPage() {
  const { paymentId } = useParams()
  const id = paymentId ?? ''
  const { user } = useAuth()
  const canAllocate = user?.permissions.includes('finance.payment.allocate') ?? false
  const canRequestRefund = user?.permissions.includes('finance.refund.request') ?? false
  const currency = useCurrency()

  const [allocateOpen, setAllocateOpen] = useState(false)
  const [refundOpen, setRefundOpen] = useState(false)
  const [adjustmentOpen, setAdjustmentOpen] = useState(false)
  const [receiptOpen, setReceiptOpen] = useState(false)

  const paymentQuery = usePayment(id)
  const payment = paymentQuery.data

  const studentsQuery = useStudentsList()
  const invoicesQuery = useInvoices({
    studentId: payment?.student_id ?? '',
  })
  const refundsQuery = useRefunds({ paymentId: id })
  const adjustmentsQuery = useAdjustmentRequests({ paymentId: id })

  const invoiceNumbers = new Map(
    (invoicesQuery.data ?? []).map((invoice) => [invoice.id, invoice.invoice_number]),
  )
  const methodLabel = 'Payment method'

  const canAllocateNow =
    canAllocate &&
    payment !== undefined &&
    (payment.status === 'COMPLETED' || payment.status === 'PARTIALLY_REVERSED') &&
    Number(payment.unallocated_amount) > 0
  const canRequestRefundNow =
    canRequestRefund &&
    payment !== undefined &&
    (payment.status === 'COMPLETED' || payment.status === 'PARTIALLY_REVERSED')

  const allocationColumns: DataTableColumn<PaymentAllocation>[] = [
    {
      key: 'invoice',
      header: 'Invoice',
      cell: (allocation) => {
        const number = invoiceNumbers.get(allocation.invoice_id)
        return number ? (
          <Link
            to={`/app/finance/invoices/${allocation.invoice_id}`}
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            {number}
          </Link>
        ) : (
          allocation.invoice_id
        )
      },
    },
    {
      key: 'amount',
      header: 'Amount',
      className: 'text-right',
      cell: (allocation) => formatMoney(allocation.amount_allocated, currency),
    },
    {
      key: 'created',
      header: 'Allocated',
      cell: (allocation) => formatDateTime(allocation.created_at),
    },
  ]

  const refundColumns: DataTableColumn<Refund>[] = [
    {
      key: 'reference',
      header: 'Refund reference',
      cell: (refund) => refund.refund_reference,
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
  ]

  const adjustmentColumns: DataTableColumn<AdjustmentRequest>[] = [
    {
      key: 'type',
      header: 'Type',
      cell: (request) => formatAdjustmentRequestType(request.request_type),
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
  ]

  const backButton = (
    <Button variant="outline" size="sm" asChild>
      <Link to="/app/finance?tab=payments">
        <ArrowLeft aria-hidden="true" />
        Back to finance
      </Link>
    </Button>
  )

  if (paymentQuery.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Payment" description="Loading payment..." />
      </div>
    )
  }

  if (paymentQuery.error || !payment) {
    return (
      <div className="space-y-6">
        <PageHeader title="Payment" actions={backButton} />
        <Alert variant="destructive">
          <AlertTitle>Could not load the payment</AlertTitle>
          <AlertDescription>
            {paymentQuery.error
              ? getErrorMessage(paymentQuery.error)
              : 'The payment does not exist.'}
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  const studentName = studentLabel(studentsQuery.data, payment.student_id)

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Payment ${payment.payment_reference}`}
        description={studentName}
        actions={
          <>
            {backButton}
            {payment.receipt_number ? (
              <Button size="sm" onClick={() => setReceiptOpen(true)}>
                View receipt
              </Button>
            ) : null}
            {canAllocateNow ? (
              <Button size="sm" variant="outline" onClick={() => setAllocateOpen(true)}>
                <Plus aria-hidden="true" />
                Allocate payment
              </Button>
            ) : null}
            {canRequestRefundNow ? (
              <>
                <Button size="sm" variant="outline" onClick={() => setRefundOpen(true)}>
                  Request refund
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setAdjustmentOpen(true)}
                >
                  Request adjustment
                </Button>
              </>
            ) : null}
          </>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Payment details</CardTitle>
        </CardHeader>
        <CardContent>
          <DetailList>
            <DetailItem label="Status">
              <PaymentStatusBadge status={payment.status} />
            </DetailItem>
            <DetailItem label="Student">{studentName}</DetailItem>
            <DetailItem label="Payment method">{methodLabel}</DetailItem>
            <DetailItem label="Payment date">
              {formatDate(payment.payment_date)}
            </DetailItem>
            <DetailItem label="Amount">
              <span className="font-medium">
                {formatMoney(payment.amount, currency)}
              </span>
            </DetailItem>
            <DetailItem label="Unallocated">
              {formatMoney(payment.unallocated_amount, currency)}
            </DetailItem>
            <DetailItem label="Transaction reference">
              {payment.transaction_reference ?? '—'}
            </DetailItem>
            <DetailItem label="Receipt number">
              {payment.receipt_number ?? '—'}
            </DetailItem>
            <DetailItem label="Receipt issued at">
              {formatDateTime(payment.receipt_issued_at)}
            </DetailItem>
            <DetailItem label="Recorded">
              {formatDateTime(payment.created_at)}
            </DetailItem>
          </DetailList>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Allocations</CardTitle>
          <CardDescription>
            Amounts credited to invoices. Refunds and reversals reduce them.
          </CardDescription>
          {canAllocateNow ? (
            <CardAction>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setAllocateOpen(true)}
              >
                <Plus aria-hidden="true" />
                Allocate payment
              </Button>
            </CardAction>
          ) : null}
        </CardHeader>
        <CardContent>
          <DataTable
            columns={allocationColumns}
            rows={payment.allocations}
            getRowId={(allocation) => allocation.id}
            emptyMessage="No allocations yet."
            caption="Payment allocations"
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Refunds</CardTitle>
          <CardDescription>Refunds requested against this payment.</CardDescription>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={refundColumns}
            rows={refundsQuery.data ?? []}
            getRowId={(refund) => refund.id}
            isLoading={refundsQuery.isLoading}
            error={refundsQuery.error ? getErrorMessage(refundsQuery.error) : null}
            emptyMessage="No refunds requested."
            caption="Payment refunds"
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Adjustment requests</CardTitle>
          <CardDescription>
            Reversal and correction requests for this payment.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={adjustmentColumns}
            rows={adjustmentsQuery.data ?? []}
            getRowId={(request) => request.id}
            isLoading={adjustmentsQuery.isLoading}
            error={
              adjustmentsQuery.error ? getErrorMessage(adjustmentsQuery.error) : null
            }
            emptyMessage="No adjustment requests."
            caption="Payment adjustment requests"
          />
        </CardContent>
      </Card>

      {allocateOpen ? (
        <PaymentAllocationDialog
          payment={payment}
          open
          onOpenChange={(open) => {
            if (!open) {
              setAllocateOpen(false)
            }
          }}
        />
      ) : null}
      {refundOpen ? (
        <RefundRequestDialog
          payment={payment}
          open
          onOpenChange={(open) => {
            if (!open) {
              setRefundOpen(false)
            }
          }}
        />
      ) : null}
      {adjustmentOpen ? (
        <PaymentAdjustmentRequestDialog
          payment={payment}
          open
          onOpenChange={(open) => {
            if (!open) {
              setAdjustmentOpen(false)
            }
          }}
        />
      ) : null}
      {receiptOpen ? (
        <ReceiptDialog
          payment={payment}
          open
          onOpenChange={(open) => {
            if (!open) {
              setReceiptOpen(false)
            }
          }}
        />
      ) : null}
    </div>
  )
}
