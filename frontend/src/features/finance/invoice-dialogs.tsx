import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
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
import { formatDate, todayIsoDate } from '@/lib/format'

import {
  useFeeStructures,
  useGradeLevels,
  useStudentEnrollments,
  useYearTerms,
} from './finance-lookups'
import {
  INVOICE_ADJUSTMENT_TYPE_VALUES,
  addDaysIso,
  formatInvoiceAdjustmentType,
  isPositiveMoney,
} from './finance-rules'

type AcademicYear = components['schemas']['AcademicYearResponse']
type Invoice = components['schemas']['InvoiceResponse']

const moneyField = z
  .string()
  .trim()
  .refine(
    (value) => isPositiveMoney(value),
    'Enter an amount greater than zero with at most two decimal places.',
  )

const invoiceSchema = z
  .object({
    student_id: z.string().min(1, 'Choose a student.'),
    enrollment_id: z.string().min(1, 'Choose an enrollment.'),
    fee_structure_id: z.string().min(1, 'Choose a fee structure.'),
    academic_term_id: z.string(),
    issue_date: z.string().min(1, 'Choose an issue date.'),
    due_date: z.string().min(1, 'Choose a due date.'),
  })
  .refine((values) => values.due_date >= values.issue_date, {
    path: ['due_date'],
    message: 'The due date must be on or after the issue date.',
  })

type InvoiceValues = z.infer<typeof invoiceSchema>

export function InvoiceFormDialog({
  year,
  open,
  onOpenChange,
}: {
  year: AcademicYear
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  const studentsQuery = useStudentsList()
  const structuresQuery = useFeeStructures(year.id)
  const termsQuery = useYearTerms(year.id)
  const gradesQuery = useGradeLevels()

  const students = (studentsQuery.data ?? []).filter(
    (student) => student.status === 'ACTIVE',
  )
  const structures = (structuresQuery.data ?? []).filter(
    (structure) => structure.is_active,
  )
  const terms = termsQuery.data ?? []
  const grades = gradesQuery.data ?? []

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<InvoiceValues>({
    resolver: zodResolver(invoiceSchema),
    defaultValues: {
      student_id: '',
      enrollment_id: '',
      fee_structure_id: '',
      academic_term_id: '',
      issue_date: todayIsoDate(),
      due_date: addDaysIso(todayIsoDate(), 30),
    },
  })

  const studentId = watch('student_id')
  const enrollmentsQuery = useStudentEnrollments(studentId, year.id)
  const enrollments = enrollmentsQuery.data ?? []
  const studentField = register('student_id')

  const gradeName = (gradeId: string) =>
    grades.find((grade) => grade.id === gradeId)?.name ?? 'Grade'

  const mutation = useMutation({
    mutationFn: async (values: InvoiceValues) => {
      const { data } = await api.POST('/api/v1/invoices', {
        body: {
          student_id: values.student_id,
          enrollment_id: values.enrollment_id,
          fee_structure_id: values.fee_structure_id,
          academic_term_id: values.academic_term_id || null,
          issue_date: values.issue_date,
          due_date: values.due_date,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Invoice generated as a draft.')
      onOpenChange(false)
      navigate(`/app/finance/invoices/${created.id}`)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>New invoice</DialogTitle>
          <DialogDescription>
            Generate a draft invoice for {year.name}. The lines, subtotal and discounts
            come from the fee structure and active student discounts. Issue the draft
            after you review it.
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
              htmlFor="invoice-student"
              error={errors.student_id?.message}
              required
            >
              <Select
                id="invoice-student"
                autoFocus
                {...studentField}
                onChange={(event) => {
                  void studentField.onChange(event)
                  setValue('enrollment_id', '')
                }}
              >
                <option value="">Choose a student</option>
                {students.map((student) => (
                  <option key={student.id} value={student.id}>
                    {studentLabel(students, student.id)}
                  </option>
                ))}
              </Select>
            </FormField>

            <FormField
              label="Enrollment"
              htmlFor="invoice-enrollment"
              error={errors.enrollment_id?.message}
              hint={
                studentId && enrollments.length === 0 && !enrollmentsQuery.isLoading
                  ? 'This student has no active enrollment for the year.'
                  : 'Must be an active enrollment for the year.'
              }
              required
            >
              <Select
                id="invoice-enrollment"
                disabled={!studentId || enrollments.length === 0}
                {...register('enrollment_id')}
              >
                <option value="">
                  {enrollmentsQuery.isLoading ? 'Loading...' : 'Choose an enrollment'}
                </option>
                {enrollments.map((enrollment) => (
                  <option key={enrollment.id} value={enrollment.id}>
                    Enrolled {formatDate(enrollment.enrollment_date)} ·{' '}
                    {enrollment.status}
                  </option>
                ))}
              </Select>
            </FormField>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Fee structure"
              htmlFor="invoice-structure"
              error={errors.fee_structure_id?.message}
              hint={
                structures.length === 0
                  ? 'No active fee structures for this year. Create one in Fees first.'
                  : 'Only active structures are listed. The grade must match the student class placement.'
              }
              required
            >
              <Select
                id="invoice-structure"
                disabled={structures.length === 0}
                {...register('fee_structure_id')}
              >
                <option value="">Choose a fee structure</option>
                {structures.map((structure) => (
                  <option key={structure.id} value={structure.id}>
                    {structure.name} · {gradeName(structure.grade_level_id)}
                  </option>
                ))}
              </Select>
            </FormField>

            <FormField
              label="Term"
              htmlFor="invoice-term"
              error={errors.academic_term_id?.message}
              hint="Leave on whole year to use annual items."
            >
              <Select id="invoice-term" {...register('academic_term_id')}>
                <option value="">Whole year</option>
                {terms.map((term) => (
                  <option key={term.id} value={term.id}>
                    Term {term.term_number} · {term.name}
                  </option>
                ))}
              </Select>
            </FormField>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Issue date"
              htmlFor="invoice-issue-date"
              error={errors.issue_date?.message}
              required
            >
              <Input id="invoice-issue-date" type="date" {...register('issue_date')} />
            </FormField>
            <FormField
              label="Due date"
              htmlFor="invoice-due-date"
              error={errors.due_date?.message}
              required
            >
              <Input id="invoice-due-date" type="date" {...register('due_date')} />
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
              Generate invoice
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

const adjustmentSchema = z.object({
  type: z.enum(INVOICE_ADJUSTMENT_TYPE_VALUES),
  amount: moneyField,
  reason: z
    .string()
    .trim()
    .min(1, 'Enter the adjustment reason.')
    .max(1000, 'Use 1000 characters or fewer.'),
})

type AdjustmentValues = z.infer<typeof adjustmentSchema>

export function InvoiceAdjustmentDialog({
  invoice,
  open,
  onOpenChange,
}: {
  invoice: Invoice
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<AdjustmentValues>({
    resolver: zodResolver(adjustmentSchema),
    defaultValues: {
      type: 'DISCOUNT',
      amount: '',
      reason: '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: AdjustmentValues) => {
      const { data } = await api.POST('/api/v1/invoices/{invoice_id}/adjustments', {
        params: { path: { invoice_id: invoice.id } },
        body: {
          type: values.type,
          amount: values.amount,
          reason: values.reason,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Invoice adjustment applied.')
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
          <DialogTitle>Adjust invoice {invoice.invoice_number}</DialogTitle>
          <DialogDescription>
            The adjustment changes the invoice total now. Discounts and credits reduce
            the total. An additional charge increases it. The server rejects a total
            that is negative or lower than the amount already paid.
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
            label="Type"
            htmlFor="invoice-adjustment-type"
            error={errors.type?.message}
            required
          >
            <Select id="invoice-adjustment-type" autoFocus {...register('type')}>
              {INVOICE_ADJUSTMENT_TYPE_VALUES.map((type) => (
                <option key={type} value={type}>
                  {formatInvoiceAdjustmentType(type)}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField
            label="Amount"
            htmlFor="invoice-adjustment-amount"
            error={errors.amount?.message}
            required
          >
            <Input
              id="invoice-adjustment-amount"
              inputMode="decimal"
              placeholder="0.00"
              {...register('amount')}
            />
          </FormField>

          <FormField
            label="Reason"
            htmlFor="invoice-adjustment-reason"
            error={errors.reason?.message}
            required
          >
            <Textarea id="invoice-adjustment-reason" rows={2} {...register('reason')} />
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
              Apply adjustment
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
