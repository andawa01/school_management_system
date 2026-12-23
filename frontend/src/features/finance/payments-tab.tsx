import { useState } from 'react'
import { Plus } from 'lucide-react'
import { Link } from 'react-router-dom'

import { getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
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
import { Select } from '@/components/ui/select'
import { useAuth } from '@/features/auth/use-auth'
import { studentLabel, useStudentsList } from '@/features/enrollment/lookups'
import { formatDate } from '@/lib/format'

import { PaymentStatusBadge } from './finance-badges'
import { useCurrency, usePaymentMethods } from './finance-lookups'
import { usePagedPayments } from './finance-paged-lookups'
import { PAYMENT_STATUS_VALUES, formatMoney } from './finance-rules'
import { PaymentFormDialog } from './payment-dialogs'

type Payment = components['schemas']['PaymentResponse']
type PaymentStatus = (typeof PAYMENT_STATUS_VALUES)[number]

export function PaymentsTab() {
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
  const pageCount = pageCountOf(paymentsQuery.data?.total ?? 0)

  const methodLabel = (id: string) => {
    const method = methods.find((row) => row.id === id)
    return method ? `${method.name} (${method.code})` : 'Unknown method'
  }

  const hasFilters = studentId !== '' || status !== '' || methodId !== ''

  const columns: DataTableColumn<Payment>[] = [
    {
      key: 'reference',
      header: 'Reference',
      cell: (payment) => (
        <Link
          to={`/app/finance/payments/${payment.id}`}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {payment.payment_reference}
        </Link>
      ),
    },
    {
      key: 'student',
      header: 'Student',
      cell: (payment) => studentLabel(students, payment.student_id),
    },
    {
      key: 'method',
      header: 'Method',
      cell: (payment) => methodLabel(payment.payment_method_id),
    },
    {
      key: 'date',
      header: 'Date',
      cell: (payment) => formatDate(payment.payment_date),
    },
    {
      key: 'amount',
      header: 'Amount',
      className: 'text-right',
      cell: (payment) => formatMoney(payment.amount, currency),
    },
    {
      key: 'unallocated',
      header: 'Unallocated',
      className: 'text-right',
      cell: (payment) => formatMoney(payment.unallocated_amount, currency),
    },
    {
      key: 'receipt',
      header: 'Receipt',
      cell: (payment) => payment.receipt_number ?? '—',
    },
    {
      key: 'status',
      header: 'Status',
      cell: (payment) => <PaymentStatusBadge status={payment.status} />,
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (payment) => (
        <Button variant="outline" size="sm" asChild>
          <Link to={`/app/finance/payments/${payment.id}`}>Open</Link>
        </Button>
      ),
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Payments</CardTitle>
        <CardDescription>
          Manual payments and receipts. Open a payment to allocate it to invoices,
          request a refund or view the receipt.
        </CardDescription>
        {canRecord ? (
          <CardAction>
            <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus aria-hidden="true" />
              Record payment
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 lg:flex-row lg:flex-wrap">
          <Select
            aria-label="Filter by student"
            className="lg:w-72"
            value={studentId}
            onChange={(event) => {
              setStudentId(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All students</option>
            {students.map((student) => (
              <option key={student.id} value={student.id}>
                {studentLabel(students, student.id)}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by payment method"
            className="lg:w-52"
            value={methodId}
            onChange={(event) => {
              setMethodId(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All methods</option>
            {methods.map((method) => (
              <option key={method.id} value={method.id}>
                {method.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by status"
            className="lg:w-48"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value as '' | PaymentStatus)
              setPage(1)
            }}
          >
            <option value="">All statuses</option>
            {PAYMENT_STATUS_VALUES.map((value) => (
              <option key={value} value={value}>
                {value === 'PARTIALLY_REVERSED'
                  ? 'Partially reversed'
                  : value.charAt(0) + value.slice(1).toLowerCase()}
              </option>
            ))}
          </Select>
          {hasFilters ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setStudentId('')
                setStatus('')
                setMethodId('')
                setSearchInput('')
                setSearch('')
                setPage(1)
              }}
            >
              Clear filters
            </Button>
          ) : null}
        </div>

        <SearchForm
          value={searchInput}
          onChange={setSearchInput}
          onSubmit={() => {
            setSearch(searchInput.trim())
            setPage(1)
          }}
          placeholder="Search by reference, receipt or student"
          ariaLabel="Search payments"
        />

        <DataTable
          columns={columns}
          rows={payments}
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
          emptyMessage={
            hasFilters || search
              ? 'No payments match these filters.'
              : 'No payments yet.'
          }
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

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
    </Card>
  )
}
