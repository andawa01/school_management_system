import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle, Pencil, Plus, Trash2 } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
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
import {
  sectionLabel,
  staffName,
  useClassSectionNames,
  useClassSections,
  useStaffList,
  useSubjectsList,
} from '@/features/enrollment/lookups'
import { formatDate } from '@/lib/format'

type ClassSubjectAssignment = components['schemas']['ClassSubjectAssignmentResponse']
type AcademicYear = components['schemas']['AcademicYearResponse']
type Subject = components['schemas']['SubjectResponse']
type Staff = components['schemas']['StaffResponse']
type ClassSection = components['schemas']['ClassSectionResponse']
type GradeLevel = components['schemas']['GradeLevelResponse']

const assignmentSchema = z.object({
  class_section_id: z.string().min(1, 'Choose a class section.'),
  subject_id: z.string().min(1, 'Choose a subject.'),
  staff_id: z.string().min(1, 'Choose a teacher.'),
  effective_from: z.string().min(1, 'Choose a start date.'),
  effective_to: z.string(),
})

type AssignmentValues = z.infer<typeof assignmentSchema>

function AssignmentDialog({
  assignment,
  year,
  sections,
  grades,
  subjects,
  staff,
  open,
  onOpenChange,
}: {
  assignment?: ClassSubjectAssignment
  year: AcademicYear
  sections: ClassSection[]
  grades: GradeLevel[]
  subjects: Subject[]
  staff: Staff[]
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isEdit = assignment !== undefined

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<AssignmentValues>({
    resolver: zodResolver(assignmentSchema),
    defaultValues: {
      class_section_id: assignment?.class_section_id ?? '',
      subject_id: assignment?.subject_id ?? '',
      staff_id: assignment?.staff_id ?? '',
      effective_from: assignment?.effective_from ?? year.start_date,
      effective_to: assignment?.effective_to ?? '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: AssignmentValues) => {
      if (assignment) {
        const { data } = await api.PATCH(
          '/api/v1/timetable/assignments/{assignment_id}',
          {
            params: { path: { assignment_id: assignment.id } },
            body: {
              staff_id: values.staff_id,
              effective_from: values.effective_from,
              effective_to: values.effective_to || null,
            },
          },
        )
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/timetable/assignments', {
        body: {
          academic_year_id: year.id,
          class_section_id: values.class_section_id,
          subject_id: values.subject_id,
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
      void queryClient.invalidateQueries({ queryKey: ['timetable'] })
      toast.success(
        assignment
          ? 'Class subject assignment updated.'
          : 'Class subject assignment added.',
      )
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
            {isEdit ? 'Edit subject assignment' : 'Assign a subject and teacher'}
          </DialogTitle>
          <DialogDescription>
            Dates must fall inside {year.name} ({formatDate(year.start_date)} to{' '}
            {formatDate(year.end_date)}). A class can have only one active assignment
            for each subject.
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
            label="Class section"
            htmlFor="assignment-class"
            error={errors.class_section_id?.message}
            required
          >
            <Select
              id="assignment-class"
              autoFocus
              disabled={isEdit}
              {...register('class_section_id')}
            >
              <option value="">Choose a class section</option>
              {sections.map((section) => (
                <option key={section.id} value={section.id}>
                  {sectionLabel(section, grades)}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField
            label="Subject"
            htmlFor="assignment-subject"
            error={errors.subject_id?.message}
            required
          >
            <Select
              id="assignment-subject"
              disabled={isEdit}
              {...register('subject_id')}
            >
              <option value="">Choose a subject</option>
              {subjects.map((subject) => (
                <option key={subject.id} value={subject.id}>
                  {subject.name} ({subject.code})
                </option>
              ))}
            </Select>
          </FormField>

          <FormField
            label="Teacher"
            htmlFor="assignment-staff"
            error={errors.staff_id?.message}
            required
          >
            <Select id="assignment-staff" {...register('staff_id')}>
              <option value="">Choose a teacher</option>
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
              htmlFor="assignment-from"
              error={errors.effective_from?.message}
              required
            >
              <Input id="assignment-from" type="date" {...register('effective_from')} />
            </FormField>
            <FormField
              label="Effective to"
              htmlFor="assignment-to"
              error={errors.effective_to?.message}
              hint="Optional. Leave blank for an open period."
            >
              <Input id="assignment-to" type="date" {...register('effective_to')} />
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
              {isEdit ? 'Save changes' : 'Add assignment'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function AssignmentsTab({
  year,
  canManage,
}: {
  year: AcademicYear
  canManage: boolean
}) {
  const queryClient = useQueryClient()
  const [sectionFilter, setSectionFilter] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; assignment: ClassSubjectAssignment } | null
  >(null)
  const [deleteTarget, setDeleteTarget] = useState<ClassSubjectAssignment | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)

  const assignmentsQuery = useQuery({
    queryKey: ['timetable', 'assignments', year.id, sectionFilter, search, page],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/timetable/assignments', {
        params: {
          query: {
            academic_year_id: year.id,
            class_section_id: sectionFilter || undefined,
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
  const subjectsQuery = useSubjectsList()
  const subjects = subjectsQuery.data ?? []
  const staffQuery = useStaffList(canManage)
  const staff = staffQuery.data ?? []
  const { names: sectionNames } = useClassSectionNames()
  const getSectionName = (sectionId: string) =>
    sectionNames.get(sectionId) ?? 'Unknown class'
  const getSubjectName = (subjectId: string) =>
    subjects.find((subject) => subject.id === subjectId)?.name ?? 'Subject'

  const deleteMutation = useMutation({
    mutationFn: async (assignment: ClassSubjectAssignment) => {
      await api.DELETE('/api/v1/timetable/assignments/{assignment_id}', {
        params: { path: { assignment_id: assignment.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['timetable'] })
      toast.success('Class subject assignment deleted.')
      setDeleteTarget(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
      toast.error(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<ClassSubjectAssignment>[] = [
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
      key: 'subject',
      header: 'Subject',
      cell: (assignment) => getSubjectName(assignment.subject_id),
    },
    {
      key: 'teacher',
      header: 'Teacher',
      cell: (assignment) => staffName(staffQuery.data, assignment.staff_id),
    },
    {
      key: 'period',
      header: 'Effective period',
      cell: (assignment) => (
        <span className="text-muted-foreground">
          {formatDate(assignment.effective_from)} to{' '}
          {assignment.effective_to ? formatDate(assignment.effective_to) : 'year end'}
        </span>
      ),
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (assignment) => (
        <div className="flex justify-end gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label="Edit subject assignment"
            onClick={() => setDialog({ mode: 'edit', assignment })}
          >
            <Pencil aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label="Delete subject assignment"
            onClick={() => {
              setDeleteError(null)
              setDeleteTarget(assignment)
            }}
          >
            <Trash2 aria-hidden="true" />
          </Button>
        </div>
      ),
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Subject assignments · {year.name}</CardTitle>
        <CardDescription>
          Assign a subject and a teacher to each class. Timetable lessons use these
          assignments.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setDialog({ mode: 'create' })}
              disabled={sections.length === 0}
            >
              <Plus aria-hidden="true" />
              Add assignment
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 sm:flex-row">
          <Select
            aria-label="Filter by class section"
            className="sm:w-72"
            value={sectionFilter}
            onChange={(event) => {
              setSectionFilter(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All class sections</option>
            {sections.map((section) => (
              <option key={section.id} value={section.id}>
                {sectionNames.get(section.id) ?? section.name}
              </option>
            ))}
          </Select>
        </div>

        {canManage && (subjectsQuery.error || staffQuery.error) ? (
          <Alert>
            <AlertDescription>
              Subject or staff names could not be loaded:{' '}
              {getErrorMessage(subjectsQuery.error ?? staffQuery.error)}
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
          placeholder="Search by class, subject or teacher"
          ariaLabel="Search subject assignments"
        />
        <DataTable
          columns={columns}
          rows={assignments}
          getRowId={(assignment) => assignment.id}
          isLoading={assignmentsQuery.isLoading || sectionsQuery.isLoading}
          error={
            assignmentsQuery.error ? getErrorMessage(assignmentsQuery.error) : null
          }
          emptyMessage="No subject assignments match these filters."
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {dialog ? (
        <AssignmentDialog
          key={dialog.mode === 'edit' ? dialog.assignment.id : 'new'}
          assignment={dialog.mode === 'edit' ? dialog.assignment : undefined}
          year={year}
          sections={sections}
          grades={grades}
          subjects={subjects}
          staff={staff}
          open
          onOpenChange={(open) => {
            if (!open) {
              setDialog(null)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open) {
            setDeleteTarget(null)
            setDeleteError(null)
          }
        }}
        title="Delete subject assignment"
        description={
          deleteTarget
            ? `Delete ${getSubjectName(deleteTarget.subject_id)} for ${getSectionName(deleteTarget.class_section_id)}? Assignments with timetable lessons cannot be deleted.`
            : ''
        }
        confirmLabel="Delete"
        onConfirm={() => {
          if (deleteTarget) {
            deleteMutation.mutate(deleteTarget)
          }
        }}
        isPending={deleteMutation.isPending}
        error={deleteError}
      />
    </Card>
  )
}
