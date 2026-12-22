import { useState } from 'react'
import { Plus } from 'lucide-react'
import { Link } from 'react-router-dom'

import { getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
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

import { InvoiceStatusBadge } from './finance-badges'
import { useCurrency, useInvoices, useYearTerms } from './finance-lookups'
import { INVOICE_STATUS_VALUES, formatMoney } from './finance-rules'
import { InvoiceFormDialog } from './invoice-dialogs'

type AcademicYear = components['schemas']['AcademicYearResponse']
type Invoice = components['schemas']['InvoiceResponse']
type InvoiceStatus = (typeof INVOICE_STATUS_VALUES)[number]

export function InvoicesTab({ year }: { year: AcademicYear }) {
  const { user } = useAuth()
  const canCreate = user?.permissions.includes('finance.invoice.create') ?? false
  const currency = useCurrency()

  const [studentId, setStudentId] = useState('')
  const [termId, setTermId] = useState('')
  const [status, setStatus] = useState<'' | InvoiceStatus>('')
  const [createOpen, setCreateOpen] = useState(false)

  const studentsQuery = useStudentsList()
  const termsQuery = useYearTerms(year.id)
  const invoicesQuery = useInvoices({
    yearId: year.id,
    studentId: studentId || undefined,
    termId: termId || undefined,
    status: status || undefined,
  })
  const students = studentsQuery.data ?? []
  const terms = termsQuery.data ?? []
  const invoices = invoicesQuery.data ?? []

  const termLabel = (termKey: string | null) => {
    if (!termKey) {
      return 'Whole year'
    }
    const term = terms.find((row) => row.id === termKey)
    return term ? `Term ${term.term_number} · ${term.name}` : 'Term'
  }

  const hasFilters = studentId !== '' || termId !== '' || status !== ''

  const columns: DataTableColumn<Invoice>[] = [
    {
      key: 'number',
      header: 'Invoice',
      cell: (invoice) => (
        <Link
          to={`/app/finance/invoices/${invoice.id}`}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {invoice.invoice_number}
        </Link>
      ),
    },
    {
      key: 'student',
      header: 'Student',
      cell: (invoice) => studentLabel(students, invoice.student_id),
    },
    {
      key: 'term',
      header: 'Term',
      cell: (invoice) => termLabel(invoice.academic_term_id),
    },
    {
      key: 'issue',
      header: 'Issued',
      cell: (invoice) => formatDate(invoice.issue_date),
    },
    {
      key: 'due',
      header: 'Due',
      cell: (invoice) => formatDate(invoice.due_date),
    },
    {
      key: 'total',
      header: 'Total',
      className: 'text-right',
      cell: (invoice) => formatMoney(invoice.total_amount, currency),
    },
    {
      key: 'balance',
      header: 'Balance',
      className: 'text-right',
      cell: (invoice) => (
        <span className="font-medium">{formatMoney(invoice.balance, currency)}</span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (invoice) => <InvoiceStatusBadge status={invoice.status} />,
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (invoice) => (
        <Button variant="outline" size="sm" asChild>
          <Link to={`/app/finance/invoices/${invoice.id}`}>Open</Link>
        </Button>
      ),
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Invoices · {year.name}</CardTitle>
        <CardDescription>
          Draft, issued and paid invoices for the year. Open an invoice to issue it,
          void it or add an adjustment.
        </CardDescription>
        {canCreate ? (
          <CardAction>
            <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus aria-hidden="true" />
              New invoice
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
            onChange={(event) => setStudentId(event.target.value)}
          >
            <option value="">All students</option>
            {students.map((student) => (
              <option key={student.id} value={student.id}>
                {studentLabel(students, student.id)}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by term"
            className="lg:w-52"
            value={termId}
            onChange={(event) => setTermId(event.target.value)}
          >
            <option value="">All terms</option>
            {terms.map((term) => (
              <option key={term.id} value={term.id}>
                Term {term.term_number} · {term.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by status"
            className="lg:w-44"
            value={status}
            onChange={(event) => setStatus(event.target.value as '' | InvoiceStatus)}
          >
            <option value="">All statuses</option>
            {INVOICE_STATUS_VALUES.map((value) => (
              <option key={value} value={value}>
                {value === 'PARTIALLY_PAID'
                  ? 'Partially paid'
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
                setTermId('')
                setStatus('')
              }}
            >
              Clear filters
            </Button>
          ) : null}
        </div>

        <DataTable
          columns={columns}
          rows={invoices}
          getRowId={(invoice) => invoice.id}
          isLoading={invoicesQuery.isLoading || studentsQuery.isLoading}
          error={
            invoicesQuery.error
              ? getErrorMessage(invoicesQuery.error)
              : studentsQuery.error
                ? getErrorMessage(studentsQuery.error)
                : termsQuery.error
                  ? getErrorMessage(termsQuery.error)
                  : null
          }
          emptyMessage={
            hasFilters
              ? 'No invoices match these filters.'
              : `No invoices for ${year.name} yet.`
          }
        />
      </CardContent>

      {createOpen ? (
        <InvoiceFormDialog
          year={year}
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
