import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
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

import { DISCOUNT_TYPE_VALUES, isPositiveMoney } from './finance-rules'
import { useFeeCategories, useGradeLevels, useYearTerms } from './finance-lookups'

type AcademicYear = components['schemas']['AcademicYearResponse']
type FeeCategory = components['schemas']['FeeCategoryResponse']
type FeeStructure = components['schemas']['FeeStructureResponse']
type FeeStructureItem = components['schemas']['FeeStructureItemResponse']

const moneyField = z
  .string()
  .trim()
  .refine(
    (value) => isPositiveMoney(value),
    'Enter an amount greater than zero with at most two decimal places.',
  )

// --- Fee categories -----------------------------------------------------

const categorySchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, 'Enter a category name.')
    .max(100, 'Use 100 characters or fewer.'),
  description: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
  is_active: z.boolean(),
})

type CategoryValues = z.infer<typeof categorySchema>

export function FeeCategoryFormDialog({
  category,
  open,
  onOpenChange,
}: {
  category?: FeeCategory
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isEdit = Boolean(category)
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CategoryValues>({
    resolver: zodResolver(categorySchema),
    defaultValues: {
      name: category?.name ?? '',
      description: category?.description ?? '',
      is_active: category?.is_active ?? true,
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: CategoryValues) => {
      const body = {
        name: values.name,
        description: values.description === '' ? null : values.description,
        is_active: values.is_active,
      }
      if (category) {
        const { data } = await api.PATCH('/api/v1/fee-categories/{category_id}', {
          params: { path: { category_id: category.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/fee-categories', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success(isEdit ? 'Fee category updated.' : 'Fee category created.')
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
          <DialogTitle>{isEdit ? 'Edit fee category' : 'New fee category'}</DialogTitle>
          <DialogDescription>
            Fee categories group structure items, such as tuition or transport.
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
            label="Name"
            htmlFor="fee-category-name"
            error={errors.name?.message}
            required
          >
            <Input id="fee-category-name" autoFocus {...register('name')} />
          </FormField>

          <FormField
            label="Description"
            htmlFor="fee-category-description"
            error={errors.description?.message}
          >
            <Textarea
              id="fee-category-description"
              rows={2}
              {...register('description')}
            />
          </FormField>

          <div className="flex items-start gap-2.5 rounded-md border p-3">
            <input
              id="fee-category-active"
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              {...register('is_active')}
            />
            <div className="space-y-0.5">
              <Label htmlFor="fee-category-active" className="cursor-pointer">
                Active
              </Label>
              <p className="text-xs text-muted-foreground">
                Inactive categories stay on record but cannot be added to new fee
                structure items.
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
              {isEdit ? 'Save changes' : 'Create category'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// --- Fee structures -----------------------------------------------------

const structureSchema = z.object({
  grade_level_id: z.string().min(1, 'Choose a grade level.'),
  name: z
    .string()
    .trim()
    .min(1, 'Enter a structure name.')
    .max(150, 'Use 150 characters or fewer.'),
  description: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
  is_active: z.boolean(),
})

type StructureValues = z.infer<typeof structureSchema>

export function FeeStructureFormDialog({
  year,
  structure,
  open,
  onOpenChange,
}: {
  year: AcademicYear
  structure?: FeeStructure
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isEdit = Boolean(structure)
  const gradesQuery = useGradeLevels()
  const grades = (gradesQuery.data ?? []).filter(
    (grade) => grade.is_active || grade.id === structure?.grade_level_id,
  )
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<StructureValues>({
    resolver: zodResolver(structureSchema),
    defaultValues: {
      grade_level_id: structure?.grade_level_id ?? '',
      name: structure?.name ?? '',
      description: structure?.description ?? '',
      is_active: structure?.is_active ?? true,
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: StructureValues) => {
      const body = {
        name: values.name,
        description: values.description === '' ? null : values.description,
        is_active: values.is_active,
      }
      if (structure) {
        const { data } = await api.PATCH('/api/v1/fee-structures/{structure_id}', {
          params: { path: { structure_id: structure.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/fee-structures', {
        body: {
          ...body,
          academic_year_id: year.id,
          grade_level_id: values.grade_level_id,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success(isEdit ? 'Fee structure updated.' : 'Fee structure created.')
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
            {isEdit ? 'Edit fee structure' : 'New fee structure'}
          </DialogTitle>
          <DialogDescription>
            {isEdit
              ? 'Change the name, description or status. The year and grade level cannot change.'
              : `Create a fee structure for ${year.name}. Each year and grade level can use the same name only once.`}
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

          {isEdit ? null : (
            <FormField
              label="Grade level"
              htmlFor="fee-structure-grade"
              error={errors.grade_level_id?.message}
              required
            >
              <Select
                id="fee-structure-grade"
                autoFocus
                {...register('grade_level_id')}
              >
                <option value="">Choose a grade level</option>
                {grades.map((grade) => (
                  <option key={grade.id} value={grade.id}>
                    {grade.name}
                  </option>
                ))}
              </Select>
            </FormField>
          )}

          <FormField
            label="Name"
            htmlFor="fee-structure-name"
            error={errors.name?.message}
            required
          >
            <Input id="fee-structure-name" autoFocus={isEdit} {...register('name')} />
          </FormField>

          <FormField
            label="Description"
            htmlFor="fee-structure-description"
            error={errors.description?.message}
          >
            <Textarea
              id="fee-structure-description"
              rows={2}
              {...register('description')}
            />
          </FormField>

          <div className="flex items-start gap-2.5 rounded-md border p-3">
            <input
              id="fee-structure-active"
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              {...register('is_active')}
            />
            <div className="space-y-0.5">
              <Label htmlFor="fee-structure-active" className="cursor-pointer">
                Active
              </Label>
              <p className="text-xs text-muted-foreground">
                Only active fee structures can be used to generate invoices.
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
              {isEdit ? 'Save changes' : 'Create structure'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// --- Fee structure items ------------------------------------------------

const structureItemSchema = z.object({
  fee_category_id: z.string().min(1, 'Choose a fee category.'),
  academic_term_id: z.string(),
  description: z
    .string()
    .trim()
    .min(1, 'Enter an item description.')
    .max(255, 'Use 255 characters or fewer.'),
  amount: moneyField,
})

type StructureItemValues = z.infer<typeof structureItemSchema>

export function FeeStructureItemFormDialog({
  year,
  structureId,
  item,
  open,
  onOpenChange,
}: {
  year: AcademicYear
  structureId: string
  item?: FeeStructureItem
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isEdit = Boolean(item)
  const categoriesQuery = useFeeCategories(open)
  const termsQuery = useYearTerms(year.id)
  const categories = (categoriesQuery.data ?? []).filter(
    (category) => category.is_active || category.id === item?.fee_category_id,
  )
  const terms = termsQuery.data ?? []
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<StructureItemValues>({
    resolver: zodResolver(structureItemSchema),
    defaultValues: {
      fee_category_id: item?.fee_category_id ?? '',
      academic_term_id: item?.academic_term_id ?? '',
      description: item?.description ?? '',
      amount: item ? String(item.amount) : '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: StructureItemValues) => {
      const body = {
        fee_category_id: values.fee_category_id,
        academic_term_id: values.academic_term_id || null,
        description: values.description,
        amount: values.amount,
      }
      if (item) {
        const { data } = await api.PATCH(
          '/api/v1/fee-structures/{structure_id}/items/{item_id}',
          {
            params: { path: { structure_id: structureId, item_id: item.id } },
            body,
          },
        )
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/fee-structures/{structure_id}/items', {
        params: { path: { structure_id: structureId } },
        body,
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success(isEdit ? 'Fee item updated.' : 'Fee item added.')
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
          <DialogTitle>{isEdit ? 'Edit fee item' : 'New fee item'}</DialogTitle>
          <DialogDescription>
            Add a charge for the whole year or for one term. Invoices use items that
            match the invoice term.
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
              label="Category"
              htmlFor="fee-item-category"
              error={errors.fee_category_id?.message}
              required
            >
              <Select id="fee-item-category" autoFocus {...register('fee_category_id')}>
                <option value="">Choose a category</option>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </Select>
            </FormField>

            <FormField
              label="Term"
              htmlFor="fee-item-term"
              error={errors.academic_term_id?.message}
              hint="Leave on whole year for annual charges."
            >
              <Select id="fee-item-term" {...register('academic_term_id')}>
                <option value="">Whole year</option>
                {terms.map((term) => (
                  <option key={term.id} value={term.id}>
                    Term {term.term_number} · {term.name}
                  </option>
                ))}
              </Select>
            </FormField>
          </div>

          <FormField
            label="Description"
            htmlFor="fee-item-description"
            error={errors.description?.message}
            required
          >
            <Input id="fee-item-description" {...register('description')} />
          </FormField>

          <FormField
            label="Amount"
            htmlFor="fee-item-amount"
            error={errors.amount?.message}
            required
          >
            <Input
              id="fee-item-amount"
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
              {isEdit ? 'Save changes' : 'Add item'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// --- Fee discounts ------------------------------------------------------

const discountSchema = z
  .object({
    student_id: z.string().min(1, 'Choose a student.'),
    discount_type: z.enum(DISCOUNT_TYPE_VALUES),
    discount_value: moneyField,
    reason: z
      .string()
      .trim()
      .min(1, 'Enter the discount reason.')
      .max(1000, 'Use 1000 characters or fewer.'),
    academic_term_id: z.string(),
    is_active: z.boolean(),
  })
  .refine(
    (values) =>
      values.discount_type !== 'PERCENTAGE' || Number(values.discount_value) <= 100,
    {
      path: ['discount_value'],
      message: 'A percentage discount must be 100 or less.',
    },
  )

type DiscountValues = z.infer<typeof discountSchema>

export function FeeDiscountFormDialog({
  year,
  open,
  onOpenChange,
}: {
  year: AcademicYear
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const studentsQuery = useStudentsList()
  const termsQuery = useYearTerms(year.id)
  const students = (studentsQuery.data ?? []).filter(
    (student) => student.status === 'ACTIVE',
  )
  const terms = termsQuery.data ?? []
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<DiscountValues>({
    resolver: zodResolver(discountSchema),
    defaultValues: {
      student_id: '',
      discount_type: 'PERCENTAGE',
      discount_value: '',
      reason: '',
      academic_term_id: '',
      is_active: true,
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: DiscountValues) => {
      const { data } = await api.POST('/api/v1/fee-discounts', {
        body: {
          student_id: values.student_id,
          discount_type: values.discount_type,
          discount_value: values.discount_value,
          reason: values.reason,
          academic_year_id: year.id,
          academic_term_id: values.academic_term_id || null,
          is_active: values.is_active,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Fee discount recorded.')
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
          <DialogTitle>New fee discount</DialogTitle>
          <DialogDescription>
            The discount is approved by your account and applies when an invoice is
            generated for {year.name}. It does not change existing invoices.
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
            label="Student"
            htmlFor="fee-discount-student"
            error={errors.student_id?.message}
            required
          >
            <Select id="fee-discount-student" autoFocus {...register('student_id')}>
              <option value="">Choose a student</option>
              {students.map((student) => (
                <option key={student.id} value={student.id}>
                  {studentLabel(students, student.id)}
                </option>
              ))}
            </Select>
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Type"
              htmlFor="fee-discount-type"
              error={errors.discount_type?.message}
              required
            >
              <Select id="fee-discount-type" {...register('discount_type')}>
                <option value="PERCENTAGE">Percentage</option>
                <option value="FIXED_AMOUNT">Fixed amount</option>
              </Select>
            </FormField>

            <FormField
              label="Value"
              htmlFor="fee-discount-value"
              error={errors.discount_value?.message}
              required
            >
              <Input
                id="fee-discount-value"
                inputMode="decimal"
                placeholder="0.00"
                {...register('discount_value')}
              />
            </FormField>
          </div>

          <FormField
            label="Term"
            htmlFor="fee-discount-term"
            error={errors.academic_term_id?.message}
            hint="Leave on whole year for an annual discount."
          >
            <Select id="fee-discount-term" {...register('academic_term_id')}>
              <option value="">Whole year</option>
              {terms.map((term) => (
                <option key={term.id} value={term.id}>
                  Term {term.term_number} · {term.name}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField
            label="Reason"
            htmlFor="fee-discount-reason"
            error={errors.reason?.message}
            required
          >
            <Textarea id="fee-discount-reason" rows={2} {...register('reason')} />
          </FormField>

          <div className="flex items-start gap-2.5 rounded-md border p-3">
            <input
              id="fee-discount-active"
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              {...register('is_active')}
            />
            <div className="space-y-0.5">
              <Label htmlFor="fee-discount-active" className="cursor-pointer">
                Active
              </Label>
              <p className="text-xs text-muted-foreground">
                Only active discounts apply to new invoices.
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
              Record discount
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
