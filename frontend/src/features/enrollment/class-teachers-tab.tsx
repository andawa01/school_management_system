import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle, Plus } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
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
import { personName } from '@/features/people/person-form'
import { formatDate } from '@/lib/format'

import { sectionLabel, staffName, useClassSections, useStaffList } from './lookups'

type ClassTeacherAssignment = components['schemas']['ClassTeacherAssignmentResponse']
type AcademicYear = components['schemas']['AcademicYearResponse']
type GradeLevel = components['schemas']['GradeLevelResponse']

const createSchema = z.object({
  class_section_id: z.string().min(1, 'Choose a class section.'),
  staff_id: z.string().min(1, 'Choose a teacher.'),
  effective_from: z.string().min(1, 'Choose a start date.'),
  effective_to: z.string(),
})

type CreateValues = z.infer<typeof createSchema>

function CreateClassTeacherDialog({
  year,
  sections,
  grades,
  open,
  onOpenChange,
}: {
  year: AcademicYear
  sections: components['schemas']['ClassSectionResponse'][]
  grades: GradeLevel[]
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const staffQuery = useStaffList()
  const staff = staffQuery.data ?? []

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CreateValues>({
    resolver: zodResolver(createSchema),
    defaultValues: {
      class_section_id: '',
      staff_id: '',
      effective_from: year.start_date,
      effective_to: '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: CreateValues) => {
      const { data } = await api.POST('/api/v1/class-teacher-assignments', {
        body: {
          academic_year_id: year.id,
          class_section_id: values.class_section_id,
          staff_id: values.staff_id,
          effective_from: values.effective_from,
          effective_to: values.effective_to || null,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['enrollments', 'class-teachers'],
      })
      toast.success('Class teacher assigned.')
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
          <DialogTitle>Assign a class teacher</DialogTitle>
          <DialogDescription>
            Dates must fall inside {year.name} ({formatDate(year.start_date)} to{' '}
            {formatDate(year.end_date)}). A class can have only one class teacher at a
            time.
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
          {staffQuery.error ? (
            <Alert variant="destructive">
              <AlertDescription>
                Could not load staff: {getErrorMessage(staffQuery.error)}
              </AlertDescription>
            </Alert>
          ) : null}

          <FormField
            label="Class section"
            htmlFor="teacher-class"
            error={errors.class_section_id?.message}
            required
          >
            <Select id="teacher-class" autoFocus {...register('class_section_id')}>
              <option value="">Choose a class section</option>
              {sections.map((section) => (
                <option key={section.id} value={section.id}>
                  {sectionLabel(section, grades)}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField
            label="Teacher"
            htmlFor="teacher-staff"
            error={errors.staff_id?.message}
            required
          >
            <Select id="teacher-staff" {...register('staff_id')}>
              <option value="">
                {staffQuery.isLoading ? 'Loading staff...' : 'Choose a teacher'}
              </option>
              {staff.map((member) => (
                <option key={member.id} value={member.id}>
                  {personName(member.person)} · {member.employee_number}
                </option>
              ))}
            </Select>
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Effective from"
              htmlFor="teacher-from"
              error={errors.effective_from?.message}
              required
            >
              <Input id="teacher-from" type="date" {...register('effective_from')} />
            </FormField>
            <FormField
              label="Effective to"
              htmlFor="teacher-to"
              error={errors.effective_to?.message}
              hint="Optional. Leave blank for an open period."
            >
              <Input id="teacher-to" type="date" {...register('effective_to')} />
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
              Assign teacher
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

const endDateSchema = z.object({
  effective_to: z.string().min(1, 'Choose an end date.'),
})

type EndDateValues = z.infer<typeof endDateSchema>

function EndAssignmentDialog({
  assignment,
  teacherName,
  className,
  year,
  open,
  onOpenChange,
}: {
  assignment: ClassTeacherAssignment
  teacherName: string
  className: string
  year: AcademicYear
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<EndDateValues>({
    resolver: zodResolver(endDateSchema),
    defaultValues: { effective_to: '' },
  })

  const mutation = useMutation({
    mutationFn: async (values: EndDateValues) => {
      const { data } = await api.PATCH(
        '/api/v1/class-teacher-assignments/{assignment_id}',
        {
          params: { path: { assignment_id: assignment.id } },
          body: { effective_to: values.effective_to },
        },
      )
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['enrollments', 'class-teachers'],
      })
      toast.success('Class teacher assignment ended.')
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Set end date</DialogTitle>
          <DialogDescription>
            End the assignment for {teacherName} in {className}. Dates must fall inside{' '}
            {year.name} and on or after {formatDate(assignment.effective_from)}.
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
            label="End date"
            htmlFor="teacher-end-date"
            error={errors.effective_to?.message}
            required
          >
            <Input
              id="teacher-end-date"
              type="date"
              min={assignment.effective_from}
              max={year.end_date}
              autoFocus
              {...register('effective_to')}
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
              Save end date
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function ClassTeachersTab({
  year,
  canManage,
}: {
  year: AcademicYear
  canManage: boolean
}) {
  const [createOpen, setCreateOpen] = useState(false)
  const [endTarget, setEndTarget] = useState<ClassTeacherAssignment | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const assignmentsQuery = useQuery({
    queryKey: ['enrollments', 'class-teachers', year.id, search, page],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/class-teacher-assignments', {
        params: {
          query: {
            academic_year_id: year.id,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
  const assignments = assignmentsQuery.data?.items ?? []
  const pageCount = pageCountOf(assignmentsQuery.data?.total ?? 0)

  const sectionsQuery = useClassSections()
  const sections = sectionsQuery.data ?? []
  const gradesQuery = useQuery({
    queryKey: ['academics', 'grade-levels'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/grade-levels')
      return data ?? []
    },
  })
  const grades = gradesQuery.data ?? []
  const staffQuery = useStaffList()

  const sectionNames = new Map(
    sections.map((section) => [section.id, sectionLabel(section, grades)]),
  )
  const getSectionName = (sectionId: string) =>
    sectionNames.get(sectionId) ?? 'Unknown class'

  const columns: DataTableColumn<ClassTeacherAssignment>[] = [
    {
      key: 'class',
      header: 'Class',
      cell: (assignment) => (
        <span className="font-medium">
          {getSectionName(assignment.class_section_id)}
        </span>
      ),
    },
    {
      key: 'teacher',
      header: 'Class teacher',
      cell: (assignment) => staffName(staffQuery.data, assignment.staff_id),
    },
    {
      key: 'effective_from',
      header: 'From',
      cell: (assignment) => formatDate(assignment.effective_from),
    },
    {
      key: 'effective_to',
      header: 'To',
      cell: (assignment) =>
        assignment.effective_to ? formatDate(assignment.effective_to) : 'Open',
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (assignment) =>
        assignment.effective_to === null ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setEndTarget(assignment)}
          >
            Set end date
          </Button>
        ) : (
          <span className="text-sm text-muted-foreground">Ended</span>
        ),
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Class teachers · {year.name}</CardTitle>
        <CardDescription>
          The class teacher for each class. Only one class teacher can be active for a
          class at a time.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setCreateOpen(true)}
              disabled={sections.length === 0}
            >
              <Plus aria-hidden="true" />
              Assign class teacher
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        {staffQuery.error ? (
          <Alert>
            <AlertDescription>
              Teacher names could not be loaded: {getErrorMessage(staffQuery.error)}
            </AlertDescription>
          </Alert>
        ) : null}
        <SearchForm
          value={searchInput}
          onChange={setSearchInput}
          onSubmit={() => {
            setSearch(searchInput.trim())
            setPage(1)
          }}
          placeholder="Search by class or teacher"
          ariaLabel="Search class teacher assignments"
        />
        <DataTable
          columns={columns}
          rows={assignments}
          getRowId={(assignment) => assignment.id}
          isLoading={
            assignmentsQuery.isLoading ||
            sectionsQuery.isLoading ||
            gradesQuery.isLoading
          }
          error={
            assignmentsQuery.error ? getErrorMessage(assignmentsQuery.error) : null
          }
          emptyMessage="No class teachers are assigned for this year."
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {createOpen ? (
        <CreateClassTeacherDialog
          year={year}
          sections={sections}
          grades={grades}
          open
          onOpenChange={(open) => {
            if (!open) {
              setCreateOpen(false)
            }
          }}
        />
      ) : null}

      {endTarget ? (
        <EndAssignmentDialog
          key={endTarget.id}
          assignment={endTarget}
          teacherName={staffName(staffQuery.data, endTarget.staff_id)}
          className={getSectionName(endTarget.class_section_id)}
          year={year}
          open
          onOpenChange={(open) => {
            if (!open) {
              setEndTarget(null)
            }
          }}
        />
      ) : null}
    </Card>
  )
}
