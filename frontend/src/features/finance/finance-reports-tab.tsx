import { useState, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { useAuth } from '@/features/auth/use-auth'
import { studentLabel, useStudentsList } from '@/features/enrollment/lookups'
import { useCurrency, useYearTerms } from './finance-lookups'
import { formatMoney } from './finance-rules'
import { formatDate } from '@/lib/format'

type AcademicYear = components['schemas']['AcademicYearResponse']

// --------------------- StudentBalancesReport ---------------------
function StudentBalancesReport({ year }: { year: AcademicYear }) {
  const { user } = useAuth()
  const currency = useCurrency()
  const canManageFees = user?.permissions.includes('finance.fees.manage') ?? false

  const terms = useYearTerms(year.id)
  const [termId, setTermId] = useState('')

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const query = useQuery<any>({
    queryKey: ['finance', 'reports', 'student-balances', year.id, termId],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/reports/financial/student-balances', {
        params: {
          query: { academic_year_id: year.id, academic_term_id: termId || undefined },
        },
      })
      if (!data || !data.items) {
        throw new Error('No data returned.')
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      return data as any
    },
    enabled: Boolean(year.id),
  })

  const totalInvoiced = useMemo(
    () => Number(query.data?.total_invoiced ?? 0),
    [query.data?.total_invoiced],
  )
  const totalPaid = useMemo(
    () => Number(query.data?.total_paid ?? 0),
    [query.data?.total_paid],
  )
  const totalBalance = useMemo(
    () => Number(query.data?.total_balance ?? 0),
    [query.data?.total_balance],
  )

  const columns: DataTableColumn<components['schemas']['StudentBalanceItem']>[] = [
    {
      key: 'admission_number',
      header: 'Admission no.',
      cell: (item) => item.admission_number,
    },
    {
      key: 'full_name',
      header: 'Name',
      cell: (item) => item.full_name,
    },
    {
      key: 'invoice_count',
      header: 'Invoices',
      cell: (item) => item.invoice_count,
    },
    {
      key: 'total_invoiced',
      header: 'Invoiced',
      className: 'text-right',
      cell: (item) => formatMoney(Number(item.total_invoiced), currency),
    },
    {
      key: 'total_paid',
      header: 'Paid',
      className: 'text-right',
      cell: (item) => formatMoney(Number(item.total_paid), currency),
    },
    {
      key: 'total_balance',
      header: 'Balance',
      className: 'text-right',
      cell: (item) => formatMoney(Number(item.total_balance), currency),
    },
  ]

  return (
    <div>
      <Card>
        <CardContent className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <label htmlFor="student-term" className="text-sm font-medium">
            Term
          </label>
          <Select
            id="student-term"
            className="sm:w-48"
            value={termId}
            onChange={(event) => setTermId(event.target.value)}
          >
            <option value="">All</option>
            {terms.data?.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </Select>
        </CardContent>
      </Card>

      {query.isLoading ? (
        <Card>
          <CardContent className="text-sm text-muted-foreground">
            Loading...
          </CardContent>
        </Card>
      ) : (query as unknown as { error: unknown }).error ? (
        <Alert variant="destructive">
          <AlertDescription>
            {getErrorMessage((query as unknown as { error: unknown }).error)}
          </AlertDescription>
        </Alert>
      ) : !canManageFees ? (
        <Alert>
          <AlertDescription>You need Finance Fees Manage permission.</AlertDescription>
        </Alert>
      ) : (
        <>
          <Card>
            <CardContent>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Invoiced
                </span>
                <span className="font-medium">
                  {formatMoney(totalInvoiced, currency)}
                </span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Paid
                </span>
                <span className="font-medium">{formatMoney(totalPaid, currency)}</span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Balance
                </span>
                <span className="font-medium">
                  {formatMoney(totalBalance, currency)}
                </span>
              </div>
            </CardContent>
          </Card>

          <DataTable
            columns={columns}
            rows={query.data?.items ?? []}
            getRowId={(item) => item.student_id}
            isLoading={query.isLoading}
            error={
              (query as unknown as { error: unknown }).error
                ? getErrorMessage((query as unknown as { error: unknown }).error)
                : null
            }
            emptyMessage="No student balance data."
            caption="Student balances"
          />
        </>
      )}
    </div>
  )
}

// --------------------- OutstandingBalancesReport ---------------------
function OutstandingBalancesReport({ year }: { year: AcademicYear }) {
  const { user } = useAuth()
  const currency = useCurrency()
  const canViewFinance = user?.permissions.includes('finance.read') ?? false

  const terms = useYearTerms(year.id)
  const [termId, setTermId] = useState('')

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const query = useQuery<any>({
    queryKey: ['finance', 'reports', 'outstanding-balances', year.id, termId],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/reports/financial/outstanding-balances', {
        params: {
          query: { academic_year_id: year.id, academic_term_id: termId || undefined },
        },
      })
      if (!data || !data.items) {
        throw new Error('No data returned.')
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      return data as any
    },
    enabled: Boolean(year.id),
  })

  const totalOutstanding = useMemo(
    () => Number(query.data?.total_outstanding ?? 0),
    [query.data?.total_outstanding],
  )

  const columns: DataTableColumn<components['schemas']['OutstandingInvoiceItem']>[] = [
    {
      key: 'invoice_number',
      header: 'Invoice',
      cell: (item) => (
        <Link
          to={`/app/finance/invoices/${item.invoice_id}`}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {item.invoice_number}
        </Link>
      ),
    },
    {
      key: 'admission_number',
      header: 'Admission no.',
      cell: (item) => item.admission_number,
    },
    {
      key: 'full_name',
      header: 'Name',
      cell: (item) => item.full_name,
    },
    {
      key: 'issue_date',
      header: 'Issued',
      cell: (item) => formatDate(item.issue_date),
    },
    {
      key: 'due_date',
      header: 'Due',
      cell: (item) => formatDate(item.due_date),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (item) => item.status,
    },
    {
      key: 'total_amount',
      header: 'Total',
      className: 'text-right',
      cell: (item) => formatMoney(Number(item.total_amount), currency),
    },
    {
      key: 'net_paid',
      header: 'Net paid',
      className: 'text-right',
      cell: (item) => formatMoney(Number(item.net_paid), currency),
    },
    {
      key: 'balance',
      header: 'Balance',
      className: 'text-right',
      cell: (item) => formatMoney(Number(item.balance), currency),
    },
  ]

  return (
    <div>
      <Card>
        <CardContent className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <label htmlFor="outstanding-term" className="text-sm font-medium">
            Term
          </label>
          <Select
            id="outstanding-term"
            className="sm:w-48"
            value={termId}
            onChange={(event) => setTermId(event.target.value)}
          >
            <option value="">All</option>
            {terms.data?.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </Select>
        </CardContent>
      </Card>

      {query.isLoading ? (
        <Card>
          <CardContent className="text-sm text-muted-foreground">
            Loading...
          </CardContent>
        </Card>
      ) : (query as unknown as { error: unknown }).error ? (
        <Alert variant="destructive">
          <AlertDescription>
            {getErrorMessage((query as unknown as { error: unknown }).error)}
          </AlertDescription>
        </Alert>
      ) : !canViewFinance ? (
        <Alert>
          <AlertDescription>You need Finance Read permission.</AlertDescription>
        </Alert>
      ) : (
        <>
          <Card>
            <CardContent>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Outstanding
                </span>
                <span className="font-medium">
                  {formatMoney(totalOutstanding, currency)}
                </span>
              </div>
            </CardContent>
          </Card>

          <DataTable
            columns={columns}
            rows={query.data?.items ?? []}
            getRowId={(item) => item.invoice_id}
            isLoading={query.isLoading}
            error={
              (query as unknown as { error: unknown }).error
                ? getErrorMessage((query as unknown as { error: unknown }).error)
                : null
            }
            emptyMessage="No outstanding balances."
            caption="Outstanding balances"
          />
        </>
      )}
    </div>
  )
}

// --------------------- CollectionsReport ---------------------
function CollectionsReport() {
  const { user } = useAuth()
  const currency = useCurrency()
  const canManageFees = user?.permissions.includes('finance.fees.manage') ?? false

  const [dateFrom, setDateFrom] = useState<string | Date>(
    new Date(new Date().setDate(1)),
  )
  const [dateTo, setDateTo] = useState<string | Date>(new Date())

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const query = useQuery<any>({
    queryKey: ['finance', 'reports', 'collections', dateFrom, dateTo],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/reports/financial/collections', {
        params: {
          query: {
            date_from:
              dateFrom instanceof Date
                ? dateFrom.toISOString().split('T')[0]
                : dateFrom,
            date_to:
              dateTo instanceof Date ? dateTo.toISOString().split('T')[0] : dateTo,
          },
        },
      })
      if (!data) {
        throw new Error('No data returned.')
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      return data as any
    },
    enabled: Boolean(dateFrom && dateTo),
  })

  const totalPayments = useMemo(
    () => Number(query.data?.total_payments ?? 0),
    [query.data?.total_payments],
  )
  const totalRefunds = useMemo(
    () => Number(query.data?.total_refunds ?? 0),
    [query.data?.total_refunds],
  )
  const totalReversals = useMemo(
    () => Number(query.data?.total_reversals ?? 0),
    [query.data?.total_reversals],
  )
  const netCollected = useMemo(
    () => Number(query.data?.net_collected ?? 0),
    [query.data?.net_collected],
  )

  const columns: DataTableColumn<components['schemas']['CollectionMethodSummary']>[] = [
    {
      key: 'method_name',
      header: 'Method',
      cell: (item) => item.method_name,
    },
    {
      key: 'total_payments',
      header: 'Payments',
      className: 'text-right',
      cell: (item) => item.total_payments,
    },
    {
      key: 'total_refunds',
      header: 'Refunds',
      className: 'text-right',
      cell: (item) => item.total_refunds,
    },
    {
      key: 'total_reversals',
      header: 'Reversals',
      className: 'text-right',
      cell: (item) => item.total_reversals,
    },
    {
      key: 'net_collected',
      header: 'Net',
      className: 'text-right',
      cell: (item) => item.net_collected,
    },
  ]

  return (
    <div>
      <Card>
        <CardContent className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <label htmlFor="collection-date-from" className="text-sm font-medium">
            From
          </label>
          <Select
            id="collection-date-from"
            className="sm:w-64"
            value={
              dateFrom instanceof Date ? dateFrom.toISOString().split('T')[0] : dateFrom
            }
            onChange={(event) => setDateFrom(event.target.value)}
          >
            <option value="">From</option>
            <option value={new Date().toISOString().split('T')[0]}>This month</option>
            <option
              value={
                new Date(new Date().setMonth(new Date().getMonth() - 1))
                  .toISOString()
                  .split('T')[0]
              }
            >
              Last month
            </option>
          </Select>
          <label htmlFor="collection-date-to" className="text-sm font-medium ml-4">
            To
          </label>
          <Select
            id="collection-date-to"
            className="sm:w-64 ml-4"
            value={dateTo instanceof Date ? dateTo.toISOString().split('T')[0] : dateTo}
            onChange={(event) => setDateTo(event.target.value)}
          >
            <option value="">To</option>
            <option value={new Date().toISOString().split('T')[0]}>This month</option>
            <option
              value={
                new Date(new Date().setMonth(new Date().getMonth() - 1))
                  .toISOString()
                  .split('T')[0]
              }
            >
              Last month
            </option>
          </Select>
        </CardContent>
      </Card>

      {query.isLoading ? (
        <Card>
          <CardContent className="text-sm text-muted-foreground">
            Loading...
          </CardContent>
        </Card>
      ) : (query as unknown as { error: unknown }).error ? (
        <Alert variant="destructive">
          <AlertDescription>
            {getErrorMessage((query as unknown as { error: unknown }).error)}
          </AlertDescription>
        </Alert>
      ) : !canManageFees ? (
        <Alert>
          <AlertDescription>You need Finance Fees Manage permission.</AlertDescription>
        </Alert>
      ) : (
        <>
          <Card>
            <CardContent>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Payments
                </span>
                <span className="font-medium">
                  {formatMoney(totalPayments, currency)}
                </span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Refunds
                </span>
                <span className="font-medium">
                  {formatMoney(totalRefunds, currency)}
                </span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Reversals
                </span>
                <span className="font-medium">
                  {formatMoney(totalReversals, currency)}
                </span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Net Collected
                </span>
                <span className="font-medium">
                  {formatMoney(netCollected, currency)}
                </span>
              </div>
            </CardContent>
          </Card>

          <DataTable
            columns={columns}
            rows={query.data?.by_method ?? []}
            getRowId={(item) => item.payment_method_id ?? '0'}
            isLoading={query.isLoading}
            error={
              (query as unknown as { error: unknown }).error
                ? getErrorMessage((query as unknown as { error: unknown }).error)
                : null
            }
            emptyMessage="No collection data."
            caption="Collections"
          />
        </>
      )}
    </div>
  )
}

// --------------------- InvoiceStatementsReport ---------------------
function InvoiceStatementsReport({ year }: { year: AcademicYear }) {
  const { user } = useAuth()
  const currency = useCurrency()
  const canViewFinance = user?.permissions.includes('finance.read') ?? false

  const terms = useYearTerms(year.id)
  const [termId, setTermId] = useState('')

  const [studentId, setStudentId] = useState('')

  const students = useStudentsList()
  const studentOptions = useMemo(
    () =>
      students.data?.map((s) => ({
        label: studentLabel(students.data, s.id),
        value: s.id,
      })) ?? [],
    [students.data],
  )

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const query = useQuery<any>({
    queryKey: ['finance', 'reports', 'invoice-statements', year.id, termId, studentId],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/reports/financial/invoice-statements', {
        params: {
          query: {
            academic_year_id: year.id,
            academic_term_id: termId || undefined,
            student_id: studentId || undefined,
          },
        },
      })
      if (!data || !data.items) {
        throw new Error('No data returned.')
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      return data as any
    },
    enabled: Boolean(year.id),
  })

  const totalInvoiced = useMemo(
    () =>
      (query.data?.items ?? []).reduce(
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (sum: number, item: any) => sum + Number(item.total_invoiced),
        0,
      ),
    [query.data?.items],
  )
  const totalPaid = useMemo(
    () =>
      (query.data?.items ?? []).reduce(
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (sum: number, item: any) => sum + Number(item.total_paid),
        0,
      ),
    [query.data?.items],
  )
  const totalBalance = useMemo(
    () =>
      (query.data?.items ?? []).reduce(
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (sum: number, item: any) => sum + Number(item.total_balance),
        0,
      ),
    [query.data?.items],
  )

  const columns: DataTableColumn<components['schemas']['StudentInvoiceStatement']>[] = [
    {
      key: 'admission_number',
      header: 'Admission no.',
      cell: (item) => item.admission_number,
    },
    {
      key: 'full_name',
      header: 'Name',
      cell: (item) => item.full_name,
    },
    {
      key: 'total_invoiced',
      header: 'Invoiced',
      className: 'text-right',
      cell: (item) => formatMoney(Number(item.total_invoiced), currency),
    },
    {
      key: 'total_paid',
      header: 'Paid',
      className: 'text-right',
      cell: (item) => formatMoney(Number(item.total_paid), currency),
    },
    {
      key: 'total_balance',
      header: 'Balance',
      className: 'text-right',
      cell: (item) => formatMoney(Number(item.total_balance), currency),
    },
  ]

  return (
    <div>
      <Card>
        <CardContent>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <label htmlFor="inv-student" className="text-sm font-medium">
              Student
            </label>
            <Select
              id="inv-student"
              className="sm:w-80"
              value={studentId}
              onChange={(event) => setStudentId(event.target.value)}
            >
              <option value="">All students</option>
              {studentOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </Select>
            <label htmlFor="inv-term" className="text-sm font-medium ml-4">
              Term
            </label>
            <Select
              id="inv-term"
              className="sm:w-80 ml-4"
              value={termId}
              onChange={(event) => setTermId(event.target.value)}
            >
              <option value="">All</option>
              {terms.data?.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </Select>
          </div>
        </CardContent>
      </Card>

      {query.isLoading ? (
        <Card>
          <CardContent className="text-sm text-muted-foreground">
            Loading...
          </CardContent>
        </Card>
      ) : (query as unknown as { error: unknown }).error ? (
        <Alert variant="destructive">
          <AlertDescription>
            {getErrorMessage((query as unknown as { error: unknown }).error)}
          </AlertDescription>
        </Alert>
      ) : !canViewFinance ? (
        <Alert>
          <AlertDescription>You need Finance Read permission.</AlertDescription>
        </Alert>
      ) : (
        <>
          <Card>
            <CardContent>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Invoiced
                </span>
                <span className="font-medium">
                  {formatMoney(totalInvoiced, currency)}
                </span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Paid
                </span>
                <span className="font-medium">{formatMoney(totalPaid, currency)}</span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Balance
                </span>
                <span className="font-medium">
                  {formatMoney(totalBalance, currency)}
                </span>
              </div>
            </CardContent>
          </Card>

          <DataTable
            columns={columns}
            rows={query.data?.items ?? []}
            getRowId={(item) => item.student_id}
            isLoading={query.isLoading}
            error={
              (query as unknown as { error: unknown }).error
                ? getErrorMessage((query as unknown as { error: unknown }).error)
                : null
            }
            emptyMessage="No invoice statement data."
            caption="Invoice statements"
          />
        </>
      )}
    </div>
  )
}

// --------------------- PaymentReconciliationReport ---------------------
function PaymentReconciliationReport() {
  const { user } = useAuth()
  const currency = useCurrency()
  const canManageFees = user?.permissions.includes('finance.fees.manage') ?? false

  const [dateFrom, setDateFrom] = useState<string | Date>(
    new Date(new Date().setDate(1)),
  )
  const [dateTo, setDateTo] = useState<string | Date>(new Date())

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const query = useQuery<any>({
    queryKey: ['finance', 'reports', 'payment-reconciliation', dateFrom, dateTo],
    queryFn: async () => {
      const { data } = await api.GET(
        '/api/v1/reports/financial/payment-reconciliation',
        {
          params: {
            query: {
              date_from:
                dateFrom instanceof Date
                  ? dateFrom.toISOString().split('T')[0]
                  : dateFrom,
              date_to:
                dateTo instanceof Date ? dateTo.toISOString().split('T')[0] : dateTo,
            },
          },
        },
      )
      if (!data || !data.items) {
        throw new Error('No data returned.')
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      return data as any
    },
    enabled: Boolean(dateFrom && dateTo),
  })

  const paymentsChecked = useMemo(
    () => Number(query.data?.summary?.payments_checked ?? 0),
    [query.data?.summary?.payments_checked],
  )
  const balancedPayments = useMemo(
    () => Number(query.data?.summary?.balanced_payments ?? 0),
    [query.data?.summary?.balanced_payments],
  )
  const unbalancedPayments = useMemo(
    () => Number(query.data?.summary?.unbalanced_payments ?? 0),
    [query.data?.summary?.unbalanced_payments],
  )
  const totalPayments = useMemo(
    () => Number(query.data?.summary?.total_payments ?? 0),
    [query.data?.summary?.total_payments],
  )
  const netAllocatedTotal = useMemo(
    () => Number(query.data?.summary?.net_allocated_total ?? 0),
    [query.data?.summary?.net_allocated_total],
  )
  const refundsTotal = useMemo(
    () => Number(query.data?.summary?.refunds_total ?? 0),
    [query.data?.summary?.refunds_total],
  )
  const reversalsTotal = useMemo(
    () => Number(query.data?.summary?.reversals_total ?? 0),
    [query.data?.summary?.reversals_total],
  )

  const columns: DataTableColumn<components['schemas']['PaymentReconciliationItem']>[] =
    [
      {
        key: 'payment_reference',
        header: 'Payment ref.',
        cell: (item) => item.payment_reference,
      },
      {
        key: 'student_id',
        header: 'Student',
        cell: (item) => item.student_id,
      },
      {
        key: 'payment_date',
        header: 'Date',
        cell: (item) => formatDate(item.payment_date),
      },
      {
        key: 'amount',
        header: 'Amount',
        className: 'text-right',
        cell: (item) => formatMoney(Number(item.amount), currency),
      },
      {
        key: 'total_allocated',
        header: 'Allocated',
        className: 'text-right',
        cell: (item) => formatMoney(Number(item.total_allocated), currency),
      },
      {
        key: 'refund_allocations',
        header: 'Refunds',
        className: 'text-right',
        cell: (item) => formatMoney(Number(item.refund_allocations), currency),
      },
      {
        key: 'reversal_allocations',
        header: 'Reversals',
        className: 'text-right',
        cell: (item) => formatMoney(Number(item.reversal_allocations), currency),
      },
      {
        key: 'net_allocated',
        header: 'Net',
        className: 'text-right',
        cell: (item) => formatMoney(Number(item.net_allocated), currency),
      },
      {
        key: 'refunds_total',
        header: 'Refunds total',
        className: 'text-right',
        cell: (item) => formatMoney(Number(item.refunds_total), currency),
      },
      {
        key: 'reversals_total',
        header: 'Reversals total',
        className: 'text-right',
        cell: (item) => formatMoney(Number(item.reversals_total), currency),
      },
      {
        key: 'unallocated_amount',
        header: 'Unallocated',
        className: 'text-right',
        cell: (item) => formatMoney(Number(item.unallocated_amount), currency),
      },
      {
        key: 'balanced',
        header: 'Balanced',
        cell: (item) => (item.balanced ? 'Yes' : 'No'),
      },
    ]

  return (
    <div>
      <Card>
        <CardContent className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <label htmlFor="recon-date-from" className="text-sm font-medium">
            From
          </label>
          <Select
            id="recon-date-from"
            className="sm:w-64"
            value={
              dateFrom instanceof Date ? dateFrom.toISOString().split('T')[0] : dateFrom
            }
            onChange={(event) => setDateFrom(event.target.value)}
          >
            <option value="">From</option>
            <option value={new Date().toISOString().split('T')[0]}>This month</option>
            <option
              value={
                new Date(new Date().setMonth(new Date().getMonth() - 1))
                  .toISOString()
                  .split('T')[0]
              }
            >
              Last month
            </option>
          </Select>
          <label htmlFor="recon-date-to" className="text-sm font-medium ml-4">
            To
          </label>
          <Select
            id="recon-date-to"
            className="sm:w-64 ml-4"
            value={dateTo instanceof Date ? dateTo.toISOString().split('T')[0] : dateTo}
            onChange={(event) => setDateTo(event.target.value)}
          >
            <option value="">To</option>
            <option value={new Date().toISOString().split('T')[0]}>This month</option>
            <option
              value={
                new Date(new Date().setMonth(new Date().getMonth() - 1))
                  .toISOString()
                  .split('T')[0]
              }
            >
              Last month
            </option>
          </Select>
        </CardContent>
      </Card>

      {query.isLoading ? (
        <Card>
          <CardContent className="text-sm text-muted-foreground">
            Loading...
          </CardContent>
        </Card>
      ) : (query as unknown as { error: unknown }).error ? (
        <Alert variant="destructive">
          <AlertDescription>
            {getErrorMessage((query as unknown as { error: unknown }).error)}
          </AlertDescription>
        </Alert>
      ) : !canManageFees ? (
        <Alert>
          <AlertDescription>You need Finance Fees Manage permission.</AlertDescription>
        </Alert>
      ) : (
        <>
          <Card>
            <CardContent>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Payments checked
                </span>
                <span className="font-medium">{paymentsChecked}</span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Balanced
                </span>
                <span className="font-medium">{balancedPayments}</span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Unbalanced
                </span>
                <span className="font-medium">{unbalancedPayments}</span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Total Payments
                </span>
                <span className="font-medium">
                  {formatMoney(totalPayments, currency)}
                </span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Net allocated
                </span>
                <span className="font-medium">
                  {formatMoney(netAllocatedTotal, currency)}
                </span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Refunds total
                </span>
                <span className="font-medium">
                  {formatMoney(refundsTotal, currency)}
                </span>
              </div>
              <div className="flex justify-between items-end">
                <span className="font-medium text-sm text-muted-foreground">
                  Reversals total
                </span>
                <span className="font-medium">
                  {formatMoney(reversalsTotal, currency)}
                </span>
              </div>
            </CardContent>
          </Card>

          <DataTable
            columns={columns}
            rows={query.data?.items ?? []}
            getRowId={(item) => item.payment_id ?? '0'}
            isLoading={query.isLoading}
            error={
              (query as unknown as { error: unknown }).error
                ? getErrorMessage((query as unknown as { error: unknown }).error)
                : null
            }
            emptyMessage="No payment reconciliation data."
            caption="Payment reconciliation"
          />
        </>
      )}
    </div>
  )
}

// --------------------- FinanceReportsTab ---------------------
export function FinanceReportsTab({ year }: { year: AcademicYear }) {
  const { user } = useAuth()
  const canViewFinance = user?.permissions.includes('finance.read') ?? false

  const [tab, setTab] = useState('student-balances')

  const tabs = []
  if (canViewFinance) {
    tabs.push({ value: 'student-balances', label: 'Student balances' })
    tabs.push({ value: 'outstanding', label: 'Outstanding' })
    tabs.push({ value: 'collections', label: 'Collections' })
    tabs.push({ value: 'invoice-statements', label: 'Invoice statements' })
    tabs.push({ value: 'payment-reconciliation', label: 'Payment reconciliation' })
  }

  if (tabs.length === 0) {
    return (
      <Alert>
        <AlertDescription>
          You need Finance Read or Fees Manage permission to view reports.
        </AlertDescription>
      </Alert>
    )
  }

  return (
    <Tabs value={tab} onValueChange={setTab}>
      <TabsList>
        {tabs.map((t) => (
          <TabsTrigger key={t.value} value={t.value}>
            {t.label}
          </TabsTrigger>
        ))}
      </TabsList>
      {canViewFinance ? (
        <TabsContent value="student-balances">
          <StudentBalancesReport year={year} />
        </TabsContent>
      ) : null}
      {canViewFinance ? (
        <TabsContent value="outstanding">
          <OutstandingBalancesReport year={year} />
        </TabsContent>
      ) : null}
      {canViewFinance ? (
        <TabsContent value="collections">
          <CollectionsReport />
        </TabsContent>
      ) : null}
      {canViewFinance ? (
        <TabsContent value="invoice-statements">
          <InvoiceStatementsReport year={year} />
        </TabsContent>
      ) : null}
      {canViewFinance ? (
        <TabsContent value="payment-reconciliation">
          <PaymentReconciliationReport />
        </TabsContent>
      ) : null}
    </Tabs>
  )
}
