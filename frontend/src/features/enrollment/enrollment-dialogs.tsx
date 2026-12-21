import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { DetailItem, DetailList } from '@/components/detail-list'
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
import { formatDate, formatEnumLabel, todayIsoDate } from '@/lib/format'

import { EnrollmentStatusBadge } from './enrollment-badges'
import { useStudentsList } from './lookups'

type Enrollment = components['schemas']['EnrollmentResponse']
type ClassPlacement = components['schemas']['ClassPlacementResponse']
type AcademicYear = components['schemas']['AcademicYearResponse']

const enrollmentSchema = z.object({
  student_id: z.string().min(1, 'Choose a student.'),
  enrollment_date: z.string().min(1, 'Choose an enrollment date.'),
  notes: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
})

type EnrollmentValues = z.infer<typeof enrollmentSchema>

export function CreateEnrollmentDialog({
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
  const students = studentsQuery.data ?? []

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<EnrollmentValues>({
    resolver: zodResolver(enrollmentSchema),
    defaultValues: {
      student_id: '',
      enrollment_date: todayIsoDate(),
      notes: '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: EnrollmentValues) => {
      const { data } = await api.POST('/api/v1/enrollments', {
        body: {
          student_id: values.student_id,
          academic_year_id: year.id,
          enrollment_date: values.enrollment_date,
          notes: values.notes || null,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['enrollments'] })
      toast.success('Student enrolled.')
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
          <DialogTitle>Enroll a student</DialogTitle>
          <DialogDescription>
            Enroll a student for {year.name}. You can add a class placement after
            enrollment.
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
            htmlFor="enrollment-student"
            error={errors.student_id?.message}
            required
          >
            <Select id="enrollment-student" autoFocus {...register('student_id')}>
              <option value="">
                {studentsQuery.isLoading ? 'Loading students...' : 'Choose a student'}
              </option>
              {students.map((student) => (
                <option key={student.id} value={student.id}>
                  {student.person.first_name} {student.person.last_name} ·{' '}
                  {student.admission_number}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField
            label="Enrollment date"
            htmlFor="enrollment-date"
            error={errors.enrollment_date?.message}
            hint={`Use a date inside ${year.name} (${formatDate(year.start_date)} to ${formatDate(year.end_date)}).`}
            required
          >
            <Input id="enrollment-date" type="date" {...register('enrollment_date')} />
          </FormField>

          <FormField
            label="Notes"
            htmlFor="enrollment-notes"
            error={errors.notes?.message}
          >
            <Textarea id="enrollment-notes" rows={2} {...register('notes')} />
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
              Enroll student
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

const placementSchema = z.object({
  class_section_id: z.string().min(1, 'Choose a class section.'),
  start_date: z.string().min(1, 'Choose a start date.'),
  reason: z.enum(['INITIAL_PLACEMENT', 'ADMINISTRATIVE_CHANGE']),
  notes: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
})

type PlacementValues = z.infer<typeof placementSchema>

const transferSchema = z.object({
  class_section_id: z.string().min(1, 'Choose a class section.'),
  effective_date: z.string().min(1, 'Choose an effective date.'),
  notes: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
})

type TransferValues = z.infer<typeof transferSchema>

export function PlacementDialog({
  enrollmentId,
  activePlacement,
  year,
  sections,
  getSectionName,
  open,
  onOpenChange,
}: {
  enrollmentId: string
  activePlacement: ClassPlacement | null
  year: AcademicYear
  sections: components['schemas']['ClassSectionResponse'][]
  getSectionName: (sectionId: string) => string
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isTransfer = activePlacement !== null

  const placementForm = useForm<PlacementValues>({
    resolver: zodResolver(placementSchema),
    defaultValues: {
      class_section_id: '',
      start_date: todayIsoDate(),
      reason: 'INITIAL_PLACEMENT',
      notes: '',
    },
  })

  const transferForm = useForm<TransferValues>({
    resolver: zodResolver(transferSchema),
    defaultValues: {
      class_section_id: '',
      effective_date: todayIsoDate(),
      notes: '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (body: Record<string, unknown>) => {
      if (isTransfer) {
        const { data } = await api.POST(
          '/api/v1/enrollments/{enrollment_id}/transfers',
          {
            params: { path: { enrollment_id: enrollmentId } },
            body: body as components['schemas']['TransferCreate'],
          },
        )
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST(
        '/api/v1/enrollments/{enrollment_id}/placements',
        {
          params: { path: { enrollment_id: enrollmentId } },
          body: body as components['schemas']['PlacementCreate'],
        },
      )
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['enrollments'] })
      toast.success(isTransfer ? 'Student transferred.' : 'Class placement added.')
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const activeSections = sections.filter((section) => section.is_active)
  const errorMessage = mutation.isError ? getErrorMessage(mutation.error) : null

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {isTransfer ? 'Transfer to another class' : 'Place in a class'}
          </DialogTitle>
          <DialogDescription>
            {isTransfer
              ? `The current class (${getSectionName(activePlacement.class_section_id)}) closes the day before the transfer date. History is kept.`
              : `Dates must fall inside ${year.name} (${formatDate(year.start_date)} to ${formatDate(year.end_date)}). Class capacity is checked on save.`}
          </DialogDescription>
        </DialogHeader>

        {isTransfer ? (
          <form
            onSubmit={transferForm.handleSubmit((values) =>
              mutation.mutate({
                class_section_id: values.class_section_id,
                effective_date: values.effective_date,
                notes: values.notes || null,
              }),
            )}
            noValidate
            className="space-y-4"
          >
            {errorMessage ? (
              <Alert variant="destructive">
                <AlertDescription>{errorMessage}</AlertDescription>
              </Alert>
            ) : null}

            <FormField
              label="New class section"
              htmlFor="transfer-section"
              error={transferForm.formState.errors.class_section_id?.message}
              required
            >
              <Select
                id="transfer-section"
                autoFocus
                {...transferForm.register('class_section_id')}
              >
                <option value="">Choose a class section</option>
                {activeSections
                  .filter((section) => section.id !== activePlacement.class_section_id)
                  .map((section) => (
                    <option key={section.id} value={section.id}>
                      {getSectionName(section.id)}
                    </option>
                  ))}
              </Select>
            </FormField>

            <FormField
              label="Effective date"
              htmlFor="transfer-date"
              error={transferForm.formState.errors.effective_date?.message}
              hint={`Must be after ${formatDate(activePlacement.start_date)}.`}
              required
            >
              <Input
                id="transfer-date"
                type="date"
                {...transferForm.register('effective_date')}
              />
            </FormField>

            <FormField
              label="Notes"
              htmlFor="transfer-notes"
              error={transferForm.formState.errors.notes?.message}
            >
              <Textarea
                id="transfer-notes"
                rows={2}
                {...transferForm.register('notes')}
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
                Transfer student
              </Button>
            </DialogFooter>
          </form>
        ) : (
          <form
            onSubmit={placementForm.handleSubmit((values) =>
              mutation.mutate({
                class_section_id: values.class_section_id,
                start_date: values.start_date,
                reason: values.reason,
                notes: values.notes || null,
              }),
            )}
            noValidate
            className="space-y-4"
          >
            {errorMessage ? (
              <Alert variant="destructive">
                <AlertDescription>{errorMessage}</AlertDescription>
              </Alert>
            ) : null}

            <FormField
              label="Class section"
              htmlFor="placement-section"
              error={placementForm.formState.errors.class_section_id?.message}
              required
            >
              <Select
                id="placement-section"
                autoFocus
                {...placementForm.register('class_section_id')}
              >
                <option value="">Choose a class section</option>
                {activeSections.map((section) => (
                  <option key={section.id} value={section.id}>
                    {getSectionName(section.id)}
                    {section.capacity != null ? ` (${section.capacity} seats)` : ''}
                  </option>
                ))}
              </Select>
            </FormField>

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                label="Start date"
                htmlFor="placement-start"
                error={placementForm.formState.errors.start_date?.message}
                required
              >
                <Input
                  id="placement-start"
                  type="date"
                  {...placementForm.register('start_date')}
                />
              </FormField>
              <FormField
                label="Reason"
                htmlFor="placement-reason"
                error={placementForm.formState.errors.reason?.message}
              >
                <Select id="placement-reason" {...placementForm.register('reason')}>
                  <option value="INITIAL_PLACEMENT">Initial placement</option>
                  <option value="ADMINISTRATIVE_CHANGE">Administrative change</option>
                </Select>
              </FormField>
            </div>

            <FormField
              label="Notes"
              htmlFor="placement-notes"
              error={placementForm.formState.errors.notes?.message}
            >
              <Textarea
                id="placement-notes"
                rows={2}
                {...placementForm.register('notes')}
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
                Add placement
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}

const ENROLLMENT_STATUSES = [
  'ENROLLED',
  'COMPLETED',
  'WITHDRAWN',
  'TRANSFERRED',
] as const

const manageSchema = z.object({
  status: z.enum(ENROLLMENT_STATUSES),
  notes: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
})

type ManageValues = z.infer<typeof manageSchema>

export function ManageEnrollmentDialog({
  enrollment,
  studentName,
  year,
  sections,
  getSectionName,
  canManage,
  open,
  onOpenChange,
}: {
  enrollment: Enrollment
  studentName: string
  year: AcademicYear
  sections: components['schemas']['ClassSectionResponse'][]
  getSectionName: (sectionId: string) => string
  canManage: boolean
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const [placementOpen, setPlacementOpen] = useState(false)

  const placementsQuery = useQuery({
    queryKey: ['enrollments', enrollment.id, 'placements'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/enrollments/{enrollment_id}/placements', {
        params: { path: { enrollment_id: enrollment.id } },
      })
      return data ?? []
    },
  })
  const placements = placementsQuery.data ?? []
  const activePlacement = placements.find((row) => row.end_date === null) ?? null

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ManageValues>({
    resolver: zodResolver(manageSchema),
    defaultValues: {
      status: enrollment.status as ManageValues['status'],
      notes: enrollment.notes ?? '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: ManageValues) => {
      const { data } = await api.PATCH('/api/v1/enrollments/{enrollment_id}', {
        params: { path: { enrollment_id: enrollment.id } },
        body: {
          status: values.status,
          notes: values.notes || null,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['enrollments'] })
      toast.success('Enrollment updated.')
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<ClassPlacement>[] = [
    {
      key: 'class',
      header: 'Class',
      cell: (placement) => (
        <span className="font-medium">
          {getSectionName(placement.class_section_id)}
        </span>
      ),
    },
    {
      key: 'start_date',
      header: 'From',
      cell: (placement) => formatDate(placement.start_date),
    },
    {
      key: 'end_date',
      header: 'To',
      cell: (placement) =>
        placement.end_date ? formatDate(placement.end_date) : 'Active',
    },
    {
      key: 'reason',
      header: 'Reason',
      cell: (placement) => formatEnumLabel(placement.reason),
    },
  ]

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{studentName}</DialogTitle>
          <DialogDescription>
            Enrollment date is {formatDate(enrollment.enrollment_date)}.
          </DialogDescription>
        </DialogHeader>

        <DetailList>
          <DetailItem label="Status">
            <EnrollmentStatusBadge status={enrollment.status} />
          </DetailItem>
          <DetailItem label="Enrollment date">
            {formatDate(enrollment.enrollment_date)}
          </DetailItem>
          <DetailItem label="Notes">{enrollment.notes ?? '—'}</DetailItem>
        </DetailList>

        {canManage ? (
          <form
            onSubmit={handleSubmit((values) => mutation.mutate(values))}
            noValidate
            className="space-y-4 rounded-md border p-4"
          >
            <h3 className="text-sm font-medium">Update enrollment</h3>
            {mutation.isError ? (
              <Alert variant="destructive">
                <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
              </Alert>
            ) : null}
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                label="Status"
                htmlFor="manage-status"
                error={errors.status?.message}
              >
                <Select id="manage-status" {...register('status')}>
                  <option value="ENROLLED">Enrolled</option>
                  <option value="COMPLETED">Completed</option>
                  <option value="WITHDRAWN">Withdrawn</option>
                  <option value="TRANSFERRED">Transferred</option>
                </Select>
              </FormField>
              <FormField
                label="Notes"
                htmlFor="manage-notes"
                error={errors.notes?.message}
              >
                <Textarea id="manage-notes" rows={2} {...register('notes')} />
              </FormField>
            </div>
            <p className="text-xs text-muted-foreground">
              A status other than enrolled closes the active class placement.
            </p>
            <div className="flex justify-end">
              <Button type="submit" size="sm" disabled={mutation.isPending}>
                {mutation.isPending ? (
                  <LoaderCircle className="animate-spin" aria-hidden="true" />
                ) : null}
                Save enrollment
              </Button>
            </div>
          </form>
        ) : null}

        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-medium">Class placements</h3>
            {canManage && enrollment.status === 'ENROLLED' ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setPlacementOpen(true)}
              >
                {activePlacement ? 'Transfer class' : 'Place in class'}
              </Button>
            ) : null}
          </div>
          <DataTable
            columns={columns}
            rows={placements}
            getRowId={(placement) => placement.id}
            isLoading={placementsQuery.isLoading}
            error={
              placementsQuery.error ? getErrorMessage(placementsQuery.error) : null
            }
            emptyMessage="No class placements yet."
          />
        </div>

        {placementOpen ? (
          <PlacementDialog
            key={activePlacement ? activePlacement.id : 'new'}
            enrollmentId={enrollment.id}
            activePlacement={activePlacement}
            year={year}
            sections={sections}
            getSectionName={getSectionName}
            open
            onOpenChange={(nextOpen) => {
              if (!nextOpen) {
                setPlacementOpen(false)
              }
            }}
          />
        ) : null}
      </DialogContent>
    </Dialog>
  )
}
