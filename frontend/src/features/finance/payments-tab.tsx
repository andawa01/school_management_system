import { useState } from 'react'
import { Plus } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'

import { getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { PAGE_SIZE, pageCountOf } from '@/api/pagination'
import { PageHeader } from '@/components/page-header'
import {
  DataTable,
  type SharedDataTableColumn,
} from '@/components/shared/DataTable'
import { RowActions } from '@/components/shared/RowActions'
import { StatusBadge } from '@/components/shared/StatusBadge'
import { useAuth } from '@/features/auth/use-auth'
import { studentLabel, useStudentsList } from '@/features/enrollment/lookups'
import { formatDate } from '@/lib/format'

import { useCurrency, usePaymentMethods } from './finance-lookups'
import { usePagedPayments } from './finance-paged-lookups'
import { PAYMENT_STATUS_VALUES, formatMoney } from './finance-rules'
import { PaymentFormDialog } from './payment-dialogs'

type Payment = components['schemas']['PaymentResponse']
type PaymentStatus = (typeof PAYMENT_STATUS_VALUES)[number]

export function PaymentsTab() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const canRecord = user?.permissions.includes('finance.payment.record') ?? false
  const currency = useCurrency()

  const [studentId, setStudentId] = useState('')
  const [status, setStatus] = useState<'' | PaymentStatus>('')
  const [methodId, setMethodId] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [createOpen, setCreateOpen] = useState(false)

  const studentsQuery = useStudentsList()
  const methodsQuery = usePaymentMethods()
  const paymentsQuery = usePagedPayments({
    studentId: studentId || undefined,
    status: status || undefined,
    methodId: methodId || undefined,
    search,
    page,
  })
  const students = studentsQuery.data ?? []
  const methods = methodsQuery.data ?? []
  const payments = paymentsQuery.data?.items ?? []
  const total = paymentsQuery.data?.total ?? 0
  const pageCount = pageCountOf(total)

  const methodLabel = (id: string) => {
    const method = methods.find((row) => row.id === id)
    return method ? `${method.name} (${method.code})` : 'Unknown method'
  }

  const hasFilters = studentId !== '' || status !== '' || methodId !== ''

  const columns: SharedDataTableColumn<Payment>[] = [
    {
      key: 'reference',
      header: 'Reference',
      render: (payment) => (
        <Link
          to={`/app/finance/payments/${payment.id}`}
          className="font-medium text-brand-blue underline-offset-4 hover:underline"
        >
          {payment.payment_reference}
        </Link>
      ),
    },
    {
      key: 'student',
      header: 'Student',
      render: (payment) => studentLabel(students, payment.student_id),
    },
    {
      key: 'method',
      header: 'Method',
      render: (payment) => methodLabel(payment.payment_method_id),
    },
    {
      key: 'date',
      header: 'Date',
      render: (payment) => formatDate(payment.payment_date),
    },
    {
      key: 'amount',
      header: 'Amount',
      align: 'right',
      render: (payment) => (
        <span className="font-medium text-slate-900">
          {formatMoney(payment.amount, currency)}
        </span>
      ),
    },
    {
      key: 'unallocated',
      header: 'Unallocated',
      align: 'right',
      render: (payment) => formatMoney(payment.unallocated_amount, currency),
    },
    {
      key: 'receipt',
      header: 'Receipt',
      render: (payment) => payment.receipt_number ?? '—',
    },
    {
      key: 'status',
      header: 'Status',
      render: (payment) => (
        <StatusBadge
          status={payment.status}
          label={
            payment.status === 'PARTIALLY_REVERSED'
              ? 'Partially reversed'
              : payment.status.charAt(0) + payment.status.slice(1).toLowerCase()
          }
        />
      ),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      align: 'right',
      render: (payment) => (
        <RowActions
          readOnly
          onView={() => navigate(`/app/finance/payments/${payment.id}`)}
          onMore={() => navigate(`/app/finance/payments/${payment.id}`)}
          viewLabel={`View payment ${payment.payment_reference}`}
          moreLabel={`More actions for ${payment.payment_reference}`}
        />
      ),
    },
  ]

  return (
    <div className="space-y-4">
      <PageHeader
        title="Payments"
        description="Manual payments and receipts. Open a payment to allocate it to invoices, request a refund or view the receipt."
      />

      <DataTable
        columns={columns}
        data={payments}
        getRowId={(payment) => payment.id}
        isLoading={
          paymentsQuery.isLoading || studentsQuery.isLoading || methodsQuery.isLoading
        }
        error={
          paymentsQuery.error
            ? getErrorMessage(paymentsQuery.error)
            : studentsQuery.error
              ? getErrorMessage(studentsQuery.error)
              : methodsQuery.error
                ? getErrorMessage(methodsQuery.error)
                : null
        }
        searchPlaceholder="Search by reference, receipt or student"
        searchValue={searchInput}
        onSearchChange={setSearchInput}
        onSearchSubmit={(value) => {
          setSearch(value)
          setPage(1)
        }}
        filters={[
          {
            key: 'student',
            label: 'All students',
            options: students.map((student) => ({
              value: student.id,
              label: studentLabel(students, student.id),
            })),
            value: studentId,
            onChange: (value) => {
              setStudentId(value)
              setPage(1)
            },
          },
          {
            key: 'method',
            label: 'All methods',
            options: methods.map((method) => ({
              value: method.id,
              label: method.name,
            })),
            value: methodId,
            onChange: (value) => {
              setMethodId(value)
              setPage(1)
            },
          },
          {
            key: 'status',
            label: 'All statuses',
            options: PAYMENT_STATUS_VALUES.map((value) => ({
              value,
              label:
                value === 'PARTIALLY_REVERSED'
                  ? 'Partially reversed'
                  : value.charAt(0) + value.slice(1).toLowerCase(),
            })),
            value: status,
            onChange: (value) => {
              setStatus(value as '' | PaymentStatus)
              setPage(1)
            },
          },
        ]}
        extraFilterButton={
          hasFilters || search
            ? {
                label: 'Clear filters',
                onClick: () => {
                  setStudentId('')
                  setStatus('')
                  setMethodId('')
                  setSearchInput('')
                  setSearch('')
                  setPage(1)
                },
              }
            : undefined
        }
        primaryAction={
          canRecord
            ? {
                label: 'Record payment',
                icon: Plus,
                onClick: () => setCreateOpen(true),
              }
            : undefined
        }
        pagination={{
          totalItems: total,
          page,
          pageSize: PAGE_SIZE,
          totalPages: pageCount,
          onPageChange: setPage,
          itemLabel: 'payments',
        }}
        emptyMessage={
          hasFilters || search
            ? 'No payments match these filters.'
            : 'No payments yet.'
        }
      />

      {createOpen ? (
        <PaymentFormDialog
          open
          onOpenChange={(open) => {
            if (!open) {
              setCreateOpen(false)
            }
          }}
        />
      ) : null}
    </div>
  )
}
