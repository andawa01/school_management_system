import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Plus } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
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
import {
  useAcademicYears,
  studentLabel,
  useStudentsList,
} from '@/features/enrollment/lookups'
import { formatDate, formatDateTime } from '@/lib/format'

import { InvoiceAdjustmentDialog } from './invoice-dialogs'
import { InvoiceStatusBadge } from './finance-badges'
import { useCurrency, useInvoice, useYearTerms } from './finance-lookups'
import { formatInvoiceAdjustmentType, formatMoney } from './finance-rules'

type InvoiceItem = components['schemas']['InvoiceItemResponse']
type InvoiceAdjustment = components['schemas']['InvoiceAdjustmentResponse']

const CAN_ADJUST_STATUSES = ['DRAFT', 'ISSUED', 'OVERDUE', 'PARTIALLY_PAID']
const CAN_VOID_STATUSES = ['DRAFT', 'ISSUED', 'OVERDUE']

export function InvoiceDetailPage() {
  const { invoiceId } = useParams()
  const id = invoiceId ?? ''
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canCreate = user?.permissions.includes('finance.invoice.create') ?? false
  const currency = useCurrency()

  const [voidOpen, setVoidOpen] = useState(false)
  const [voidError, setVoidError] = useState<string | null>(null)
  const [adjustmentOpen, setAdjustmentOpen] = useState(false)

  const invoiceQuery = useInvoice(id)
  const invoice = invoiceQuery.data
  const yearsQuery = useAcademicYears()
  const termsQuery = useYearTerms(invoice?.academic_year_id ?? '')
  const studentsQuery = useStudentsList()

  const issueMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.POST('/api/v1/invoices/{invoice_id}/issue', {
        params: { path: { invoice_id: id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Invoice issued.')
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const voidMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.POST('/api/v1/invoices/{invoice_id}/void', {
        params: { path: { invoice_id: id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Invoice voided.')
      setVoidOpen(false)
      setVoidError(null)
    },
    onError: (error) => {
      setVoidError(getErrorMessage(error))
    },
  })

  const backButton = (
    <Button variant="outline" size="sm" asChild>
      <Link to="/app/finance?tab=invoices">
        <ArrowLeft aria-hidden="true" />
        Back to finance
      </Link>
    </Button>
  )

  if (invoiceQuery.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Invoice" description="Loading invoice..." />
      </div>
    )
  }

  if (invoiceQuery.error || !invoice) {
    return (
      <div className="space-y-6">
        <PageHeader title="Invoice" actions={backButton} />
        <Alert variant="destructive">
          <AlertTitle>Could not load the invoice</AlertTitle>
          <AlertDescription>
            {invoiceQuery.error
              ? getErrorMessage(invoiceQuery.error)
              : 'The invoice does not exist.'}
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  const yearName =
    (yearsQuery.data ?? []).find((year) => year.id === invoice.academic_year_id)
      ?.name ?? 'Unknown year'
  const term = (termsQuery.data ?? []).find(
    (row) => row.id === invoice.academic_term_id,
  )
  const termLabel = term ? `Term ${term.term_number} · ${term.name}` : 'Whole year'

  const itemColumns: DataTableColumn<InvoiceItem>[] = [
    {
      key: 'description',
      header: 'Description',
      cell: (item) => <span className="font-medium">{item.description}</span>,
    },
    {
      key: 'quantity',
      header: 'Quantity',
      className: 'text-right',
      cell: (item) => Number(item.quantity),
    },
    {
      key: 'unit',
      header: 'Unit amount',
      className: 'text-right',
      cell: (item) => formatMoney(item.unit_amount, currency),
    },
    {
      key: 'total',
      header: 'Total',
      className: 'text-right',
      cell: (item) => formatMoney(item.total_amount, currency),
    },
  ]

  const adjustmentColumns: DataTableColumn<InvoiceAdjustment>[] = [
    {
      key: 'type',
      header: 'Type',
      cell: (adjustment) => formatInvoiceAdjustmentType(adjustment.type),
    },
    {
      key: 'amount',
      header: 'Amount',
      className: 'text-right',
      cell: (adjustment) => formatMoney(adjustment.amount, currency),
    },
    {
      key: 'reason',
      header: 'Reason',
      className: 'whitespace-normal',
      cell: (adjustment) => adjustment.reason,
    },
    {
      key: 'created',
      header: 'Applied',
      cell: (adjustment) => formatDateTime(adjustment.created_at),
    },
  ]

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Invoice ${invoice.invoice_number}`}
        description={studentLabel(studentsQuery.data, invoice.student_id, 'Student')}
        actions={
          <>
            {backButton}
            {canCreate && invoice.status === 'DRAFT' ? (
              <Button
                size="sm"
                disabled={issueMutation.isPending}
                onClick={() => issueMutation.mutate()}
              >
                Issue invoice
              </Button>
            ) : null}
            {canCreate && CAN_ADJUST_STATUSES.includes(invoice.status) ? (
              <Button
                size="sm"
                variant="outline"
                onClick={() => setAdjustmentOpen(true)}
              >
                <Plus aria-hidden="true" />
                Add adjustment
              </Button>
            ) : null}
            {canCreate && CAN_VOID_STATUSES.includes(invoice.status) ? (
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setVoidError(null)
                  setVoidOpen(true)
                }}
              >
                Void invoice
              </Button>
            ) : null}
          </>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Invoice details</CardTitle>
        </CardHeader>
        <CardContent>
          <DetailList>
            <DetailItem label="Status">
              <InvoiceStatusBadge status={invoice.status} />
            </DetailItem>
            <DetailItem label="Student">
              {studentLabel(studentsQuery.data, invoice.student_id)}
            </DetailItem>
            <DetailItem label="Academic year">{yearName}</DetailItem>
            <DetailItem label="Term">{termLabel}</DetailItem>
            <DetailItem label="Issue date">{formatDate(invoice.issue_date)}</DetailItem>
            <DetailItem label="Due date">{formatDate(invoice.due_date)}</DetailItem>
            <DetailItem label="Total amount">
              <span className="font-medium">
                {formatMoney(invoice.total_amount, currency)}
              </span>
            </DetailItem>
            <DetailItem label="Balance">
              <span className="font-medium">
                {formatMoney(invoice.balance, currency)}
              </span>
            </DetailItem>
            <DetailItem label="Issued at">
              {formatDateTime(invoice.issued_at)}
            </DetailItem>
          </DetailList>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Items</CardTitle>
          <CardDescription>
            Lines are a copy from the fee structure at generation time.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DataTable
            columns={itemColumns}
            rows={invoice.items}
            getRowId={(item) => item.id}
            emptyMessage="This invoice has no items."
            caption="Invoice items"
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Adjustments</CardTitle>
          <CardDescription>
            Discounts and credits lower the total. Additional charges raise it.
          </CardDescription>
          {canCreate && CAN_ADJUST_STATUSES.includes(invoice.status) ? (
            <CardAction>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setAdjustmentOpen(true)}
              >
                <Plus aria-hidden="true" />
                Add adjustment
              </Button>
            </CardAction>
          ) : null}
        </CardHeader>
        <CardContent>
          <DataTable
            columns={adjustmentColumns}
            rows={invoice.adjustments}
            getRowId={(adjustment) => adjustment.id}
            emptyMessage="No adjustments on this invoice."
            caption="Invoice adjustments"
          />
        </CardContent>
      </Card>

      {adjustmentOpen ? (
        <InvoiceAdjustmentDialog
          invoice={invoice}
          open
          onOpenChange={(open) => {
            if (!open) {
              setAdjustmentOpen(false)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={voidOpen}
        onOpenChange={(open) => {
          if (!open) {
            setVoidOpen(false)
            setVoidError(null)
          }
        }}
        title="Void invoice"
        description={`Void invoice ${invoice.invoice_number}? Only unpaid draft or issued invoices can be voided. This cannot be undone.`}
        confirmLabel="Void invoice"
        onConfirm={() => voidMutation.mutate()}
        isPending={voidMutation.isPending}
        error={voidError}
      />
    </div>
  )
}
