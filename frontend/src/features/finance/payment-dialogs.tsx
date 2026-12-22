import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Download, LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { DetailItem, DetailList } from '@/components/detail-list'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { studentLabel, useStudentsList } from '@/features/enrollment/lookups'
import { formatDate, formatDateTime, todayIsoDate } from '@/lib/format'

import {
  useCurrency,
  useInvoices,
  usePaymentMethods,
  useSchoolSettings,
} from './finance-lookups'
import {
  ADJUSTMENT_REQUEST_TYPE_VALUES,
  escapeHtml,
  formatAdjustmentRequestType,
  formatMoney,
  isPositiveMoney,
} from './finance-rules'

type Invoice = components['schemas']['InvoiceResponse']
type Payment = components['schemas']['PaymentResponse']
type PaymentAllocation = components['schemas']['PaymentAllocationResponse']
type PaymentMethod = components['schemas']['PaymentMethodResponse']

const moneyField = z
  .string()
  .trim()
  .refine(
    (value) => isPositiveMoney(value),
    'Enter an amount greater than zero with at most two decimal places.',
  )

// --- Payment methods ----------------------------------------------------

const methodSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, 'Enter a method name.')
    .max(100, 'Use 100 characters or fewer.'),
  code: z
    .string()
    .trim()
    .min(1, 'Enter a method code.')
    .max(40, 'Use 40 characters or fewer.'),
  is_active: z.boolean(),
})

type MethodValues = z.infer<typeof methodSchema>

export function PaymentMethodFormDialog({
  method,
  open,
  onOpenChange,
}: {
  method?: PaymentMethod
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isEdit = Boolean(method)
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<MethodValues>({
    resolver: zodResolver(methodSchema),
    defaultValues: {
      name: method?.name ?? '',
      code: method?.code ?? '',
      is_active: method?.is_active ?? true,
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: MethodValues) => {
      const body = {
        name: values.name,
        code: values.code,
        is_active: values.is_active,
      }
      if (method) {
        const { data } = await api.PATCH('/api/v1/payment-methods/{method_id}', {
          params: { path: { method_id: method.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/payment-methods', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success(isEdit ? 'Payment method updated.' : 'Payment method created.')
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {isEdit ? 'Edit payment method' : 'New payment method'}
          </DialogTitle>
          <DialogDescription>
            Payment methods are the channels used to record manual payments, such as
            cash, bank transfer or mobile money.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit((values) => mutation.mutate(values))}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Name"
              htmlFor="payment-method-name"
              error={errors.name?.message}
              required
            >
              <Input id="payment-method-name" autoFocus {...register('name')} />
            </FormField>
            <FormField
              label="Code"
              htmlFor="payment-method-code"
              error={errors.code?.message}
              hint="For example CASH or BANK."
              required
            >
              <Input id="payment-method-code" {...register('code')} />
            </FormField>
          </div>

          <div className="flex items-start gap-2.5 rounded-md border p-3">
            <input
              id="payment-method-active"
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              {...register('is_active')}
            />
            <div className="space-y-0.5">
              <Label htmlFor="payment-method-active" className="cursor-pointer">
                Active
              </Label>
              <p className="text-xs text-muted-foreground">
                Only active methods can be used for new payments.
              </p>
            </div>
          </div>

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : null}
              {isEdit ? 'Save changes' : 'Create method'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// --- Record payment -----------------------------------------------------

const paymentSchema = z.object({
  student_id: z.string().min(1, 'Choose a student.'),
  amount: moneyField,
  payment_method_id: z.string().min(1, 'Choose a payment method.'),
  payment_date: z.string().min(1, 'Choose a payment date.'),
  payment_reference: z
    .string()
    .trim()
    .min(1, 'Enter a payment reference.')
    .max(80, 'Use 80 characters or fewer.'),
  transaction_reference: z.string().trim().max(120, 'Use 120 characters or fewer.'),
})

type PaymentValues = z.infer<typeof paymentSchema>

export function PaymentFormDialog({
  open,
  onOpenChange,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const studentsQuery = useStudentsList()
  const methodsQuery = usePaymentMethods()
  const students = studentsQuery.data ?? []
  const methods = (methodsQuery.data ?? []).filter((method) => method.is_active)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<PaymentValues>({
    resolver: zodResolver(paymentSchema),
    defaultValues: {
      student_id: '',
      amount: '',
      payment_method_id: '',
      payment_date: todayIsoDate(),
      payment_reference: '',
      transaction_reference: '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: PaymentValues) => {
      const { data } = await api.POST('/api/v1/payments', {
        body: {
          student_id: values.student_id,
          amount: values.amount,
          payment_method_id: values.payment_method_id,
          transaction_reference: values.transaction_reference || null,
          payment_date: values.payment_date,
          payment_reference: values.payment_reference,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Payment recorded.')
      onOpenChange(false)
      navigate(`/app/finance/payments/${created.id}`)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Record payment</DialogTitle>
          <DialogDescription>
            Record a manual payment and create its receipt. Allocate the payment to
            invoices from the payment page.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit((values) => mutation.mutate(values))}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Student"
              htmlFor="payment-student"
              error={errors.student_id?.message}
              required
            >
              <Select id="payment-student" autoFocus {...register('student_id')}>
                <option value="">Choose a student</option>
                {students.map((student) => (
                  <option key={student.id} value={student.id}>
                    {studentLabel(students, student.id)}
                  </option>
                ))}
              </Select>
            </FormField>

            <FormField
              label="Payment method"
              htmlFor="payment-method"
              error={errors.payment_method_id?.message}
              hint={
                methods.length === 0
                  ? 'No active payment methods. Add one in the Payment methods tab.'
                  : undefined
              }
              required
            >
              <Select
                id="payment-method"
                disabled={methods.length === 0}
                {...register('payment_method_id')}
              >
                <option value="">Choose a payment method</option>
                {methods.map((method) => (
                  <option key={method.id} value={method.id}>
                    {method.name} · {method.code}
                  </option>
                ))}
              </Select>
            </FormField>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Amount"
              htmlFor="payment-amount"
              error={errors.amount?.message}
              required
            >
              <Input
                id="payment-amount"
                inputMode="decimal"
                placeholder="0.00"
                {...register('amount')}
              />
            </FormField>

            <FormField
              label="Payment date"
              htmlFor="payment-date"
              error={errors.payment_date?.message}
              required
            >
              <Input id="payment-date" type="date" {...register('payment_date')} />
            </FormField>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Payment reference"
              htmlFor="payment-reference"
              error={errors.payment_reference?.message}
              hint="Must be unique. Duplicate references are rejected."
              required
            >
              <Input id="payment-reference" {...register('payment_reference')} />
            </FormField>

            <FormField
              label="Transaction reference"
              htmlFor="payment-transaction-reference"
              error={errors.transaction_reference?.message}
              hint="Optional. For example a bank slip number."
            >
              <Input
                id="payment-transaction-reference"
                {...register('transaction_reference')}
              />
            </FormField>
          </div>

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : null}
              Record payment
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// --- Payment allocation -------------------------------------------------

export function PaymentAllocationDialog({
  payment,
  open,
  onOpenChange,
}: {
  payment: Payment
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const currency = useCurrency()
  const invoicesQuery = useInvoices({ studentId: payment.student_id })
  const invoices = invoicesQuery.data ?? []
  const eligible = invoices.filter(
    (invoice) =>
      ['ISSUED', 'PARTIALLY_PAID', 'OVERDUE'].includes(invoice.status) &&
      Number(invoice.balance) > 0,
  )
  const available = Number(payment.unallocated_amount)

  const allocationSchema = z
    .object({
      invoice_id: z.string().min(1, 'Choose an invoice.'),
      amount: moneyField,
    })
    .superRefine((values, ctx) => {
      if (!isPositiveMoney(values.amount)) {
        return
      }
      const amount = Number(values.amount)
      if (amount > available) {
        ctx.addIssue({
          code: 'custom',
          path: ['amount'],
          message: `The amount cannot exceed the unallocated payment amount (${formatMoney(payment.unallocated_amount, currency)}).`,
        })
      }
      const invoice = eligible.find((row) => row.id === values.invoice_id)
      if (invoice && amount > Number(invoice.balance)) {
        ctx.addIssue({
          code: 'custom',
          path: ['amount'],
          message: `The amount cannot exceed the invoice balance (${formatMoney(invoice.balance, currency)}).`,
        })
      }
    })

  type AllocationValues = z.infer<typeof allocationSchema>

  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors },
  } = useForm<AllocationValues>({
    resolver: zodResolver(allocationSchema),
    defaultValues: {
      invoice_id: '',
      amount: '',
    },
  })

  const invoiceField = register('invoice_id')
  const selectedInvoiceId = watch('invoice_id')
  const selectedInvoice = eligible.find((row) => row.id === selectedInvoiceId)

  const mutation = useMutation({
    mutationFn: async (values: AllocationValues) => {
      const { data } = await api.POST('/api/v1/payments/{payment_id}/allocations', {
        params: { path: { payment_id: payment.id } },
        body: { invoice_id: values.invoice_id, amount: values.amount },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Payment allocated to the invoice.')
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const suggestedAmount = (invoice: Invoice): string => {
    const value = Math.min(available, Number(invoice.balance))
    return value > 0 ? value.toFixed(2) : ''
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Allocate payment</DialogTitle>
          <DialogDescription>
            Payment {payment.payment_reference} has{' '}
            {formatMoney(payment.unallocated_amount, currency)} unallocated. Choose an
            issued invoice for the same student.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit((values) => mutation.mutate(values))}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          <FormField
            label="Invoice"
            htmlFor="allocation-invoice"
            error={errors.invoice_id?.message}
            hint={
              eligible.length === 0 && !invoicesQuery.isLoading
                ? 'No open invoices for this student. Issue an invoice first.'
                : selectedInvoice
                  ? `Invoice total ${formatMoney(selectedInvoice.total_amount, currency)} · balance ${formatMoney(selectedInvoice.balance, currency)}`
                  : undefined
            }
            required
          >
            <Select
              id="allocation-invoice"
              autoFocus
              disabled={eligible.length === 0}
              {...invoiceField}
              onChange={(event) => {
                void invoiceField.onChange(event)
                const invoice = eligible.find((row) => row.id === event.target.value)
                setValue('amount', invoice ? suggestedAmount(invoice) : '', {
                  shouldValidate: true,
                })
              }}
            >
              <option value="">Choose an invoice</option>
              {eligible.map((invoice) => (
                <option key={invoice.id} value={invoice.id}>
                  {invoice.invoice_number} · balance{' '}
                  {formatMoney(invoice.balance, currency)}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField
            label="Amount"
            htmlFor="allocation-amount"
            error={errors.amount?.message}
            hint={`Available unallocated amount: ${formatMoney(payment.unallocated_amount, currency)}.`}
            required
          >
            <Input
              id="allocation-amount"
              inputMode="decimal"
              placeholder="0.00"
              {...register('amount')}
            />
          </FormField>

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : null}
              Allocate payment
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// --- Refund request -----------------------------------------------------

const refundSchema = z.object({
  amount: moneyField,
  reason: z
    .string()
    .trim()
    .min(1, 'Enter the refund reason.')
    .max(1000, 'Use 1000 characters or fewer.'),
})

type RefundValues = z.infer<typeof refundSchema>

export function RefundRequestDialog({
  payment,
  open,
  onOpenChange,
}: {
  payment: Payment
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const currency = useCurrency()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RefundValues>({
    resolver: zodResolver(refundSchema),
    defaultValues: {
      amount: '',
      reason: '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: RefundValues) => {
      const { data } = await api.POST('/api/v1/payments/{payment_id}/refunds', {
        params: { path: { payment_id: payment.id } },
        body: { amount: values.amount, reason: values.reason },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Refund request sent for review.')
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Request refund</DialogTitle>
          <DialogDescription>
            The payment amount is {formatMoney(payment.amount, currency)}. A different
            user with refund approval permission must review the request. The server
            rejects amounts above the remaining refundable balance.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit((values) => mutation.mutate(values))}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          <FormField
            label="Amount"
            htmlFor="refund-amount"
            error={errors.amount?.message}
            required
          >
            <Input
              id="refund-amount"
              autoFocus
              inputMode="decimal"
              placeholder="0.00"
              {...register('amount')}
            />
          </FormField>

          <FormField
            label="Reason"
            htmlFor="refund-reason"
            error={errors.reason?.message}
            required
          >
            <Textarea id="refund-reason" rows={2} {...register('reason')} />
          </FormField>

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : null}
              Send request
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// --- Payment adjustment request -----------------------------------------

const adjustmentRequestSchema = z.object({
  request_type: z.enum(ADJUSTMENT_REQUEST_TYPE_VALUES),
  reason: z
    .string()
    .trim()
    .min(1, 'Enter the adjustment reason.')
    .max(1000, 'Use 1000 characters or fewer.'),
})

type AdjustmentRequestValues = z.infer<typeof adjustmentRequestSchema>

export function PaymentAdjustmentRequestDialog({
  payment,
  open,
  onOpenChange,
}: {
  payment: Payment
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<AdjustmentRequestValues>({
    resolver: zodResolver(adjustmentRequestSchema),
    defaultValues: {
      request_type: 'REVERSAL',
      reason: '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: AdjustmentRequestValues) => {
      const { data } = await api.POST(
        '/api/v1/payments/{payment_id}/adjustment-requests',
        {
          params: { path: { payment_id: payment.id } },
          body: {
            request_type: values.request_type,
            reason: values.reason,
          },
        },
      )
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Payment adjustment request sent for review.')
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Request payment adjustment</DialogTitle>
          <DialogDescription>
            Use a reversal request to reverse part or all of payment{' '}
            {payment.payment_reference}. A different user with reversal approval
            permission must review the request. Only one reversal request can be pending
            for a payment.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit((values) => mutation.mutate(values))}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          <FormField
            label="Request type"
            htmlFor="adjustment-request-type"
            error={errors.request_type?.message}
            required
          >
            <Select
              id="adjustment-request-type"
              autoFocus
              {...register('request_type')}
            >
              {ADJUSTMENT_REQUEST_TYPE_VALUES.map((type) => (
                <option key={type} value={type}>
                  {formatAdjustmentRequestType(type)}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField
            label="Reason"
            htmlFor="adjustment-request-reason"
            error={errors.reason?.message}
            required
          >
            <Textarea id="adjustment-request-reason" rows={2} {...register('reason')} />
          </FormField>

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : null}
              Send request
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// --- Receipt ------------------------------------------------------------

export function ReceiptDialog({
  payment,
  open,
  onOpenChange,
}: {
  payment: Payment
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const currency = useCurrency()
  const settingsQuery = useSchoolSettings()
  const studentsQuery = useStudentsList()
  const methodsQuery = usePaymentMethods()
  const invoicesQuery = useInvoices({ studentId: payment.student_id })

  const schoolName = settingsQuery.data?.school_name ?? 'School'
  const studentName = studentLabel(studentsQuery.data, payment.student_id, 'Student')
  const method =
    (methodsQuery.data ?? []).find((row) => row.id === payment.payment_method_id) ??
    null
  const methodName = method ? `${method.name} (${method.code})` : 'Payment method'
  const invoiceNumbers = new Map(
    (invoicesQuery.data ?? []).map((invoice) => [invoice.id, invoice.invoice_number]),
  )

  const allocationColumns: DataTableColumn<PaymentAllocation>[] = [
    {
      key: 'invoice',
      header: 'Invoice',
      cell: (allocation) =>
        invoiceNumbers.get(allocation.invoice_id) ?? allocation.invoice_id,
    },
    {
      key: 'amount',
      header: 'Amount',
      className: 'text-right',
      cell: (allocation) => formatMoney(allocation.amount_allocated, currency),
    },
    {
      key: 'date',
      header: 'Allocated',
      cell: (allocation) => formatDateTime(allocation.created_at),
    },
  ]

  const downloadReceipt = () => {
    if (!payment.receipt_number) {
      return
    }
    const rows = payment.allocations
      .map((allocation) => {
        const invoiceNumber =
          invoiceNumbers.get(allocation.invoice_id) ?? allocation.invoice_id
        return `<tr><td>${escapeHtml(invoiceNumber)}</td><td style="text-align:right">${escapeHtml(
          formatMoney(allocation.amount_allocated, currency),
        )}</td><td>${escapeHtml(formatDateTime(allocation.created_at))}</td></tr>`
      })
      .join('')
    const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Receipt ${escapeHtml(payment.receipt_number)}</title>
<style>
  body { font-family: Arial, sans-serif; margin: 2rem; color: #111; }
  h1 { font-size: 1.25rem; margin: 0 0 0.25rem; }
  h2 { font-size: 1rem; margin: 1.5rem 0 0.5rem; }
  table { border-collapse: collapse; width: 100%; margin-top: 0.5rem; }
  th, td { border: 1px solid #ccc; padding: 0.4rem 0.6rem; text-align: left; font-size: 0.9rem; }
  .meta { margin-top: 1rem; }
  .meta div { margin-bottom: 0.35rem; }
  .muted { color: #555; font-size: 0.85rem; }
</style>
</head>
<body>
  <h1>${escapeHtml(schoolName)}</h1>
  <p class="muted">Payment receipt ${escapeHtml(payment.receipt_number)}</p>
  <div class="meta">
    <div><strong>Issued:</strong> ${escapeHtml(formatDateTime(payment.receipt_issued_at))}</div>
    <div><strong>Student:</strong> ${escapeHtml(studentName)}</div>
    <div><strong>Payment reference:</strong> ${escapeHtml(payment.payment_reference)}</div>
    <div><strong>Payment date:</strong> ${escapeHtml(formatDate(payment.payment_date))}</div>
    <div><strong>Method:</strong> ${escapeHtml(methodName)}</div>
    <div><strong>Amount:</strong> ${escapeHtml(formatMoney(payment.amount, currency))}</div>
    <div><strong>Unallocated amount:</strong> ${escapeHtml(formatMoney(payment.unallocated_amount, currency))}</div>
    ${payment.transaction_reference ? `<div><strong>Transaction reference:</strong> ${escapeHtml(payment.transaction_reference)}</div>` : ''}
    <div><strong>Status:</strong> ${escapeHtml(payment.status)}</div>
  </div>
  <h2>Allocations</h2>
  ${
    rows
      ? `<table><thead><tr><th>Invoice</th><th style="text-align:right">Amount</th><th>Allocated</th></tr></thead><tbody>${rows}</tbody></table>`
      : '<p class="muted">No allocations for this payment.</p>'
  }
</body>
</html>`
    const blob = new Blob([html], { type: 'text/html;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `${payment.receipt_number}.html`
    document.body.appendChild(anchor)
    anchor.click()
    anchor.remove()
    URL.revokeObjectURL(url)
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Receipt {payment.receipt_number ?? ''}</DialogTitle>
          <DialogDescription>
            {schoolName}. Download the receipt as an HTML file that you can print from a
            browser.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <DetailList>
            <DetailItem label="Receipt number">
              {payment.receipt_number ?? '—'}
            </DetailItem>
            <DetailItem label="Issued at">
              {formatDateTime(payment.receipt_issued_at)}
            </DetailItem>
            <DetailItem label="Student">{studentName}</DetailItem>
            <DetailItem label="Payment reference">
              {payment.payment_reference}
            </DetailItem>
            <DetailItem label="Payment date">
              {formatDate(payment.payment_date)}
            </DetailItem>
            <DetailItem label="Method">{methodName}</DetailItem>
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
          </DetailList>

          <DataTable
            columns={allocationColumns}
            rows={payment.allocations}
            getRowId={(allocation) => allocation.id}
            emptyMessage="No allocations for this payment."
            caption="Receipt allocations"
          />
        </div>

        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          {payment.receipt_number ? (
            <Button type="button" onClick={downloadReceipt}>
              <Download aria-hidden="true" />
              Download receipt
            </Button>
          ) : null}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
