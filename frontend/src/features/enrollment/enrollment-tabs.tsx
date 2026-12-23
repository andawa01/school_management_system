import { useState } from 'react'
import { useQueries, useQuery } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { Link } from 'react-router-dom'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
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
import { Select } from '@/components/ui/select'
import { formatDate } from '@/lib/format'

import { EnrollmentStatusBadge } from './enrollment-badges'
import { CreateEnrollmentDialog, ManageEnrollmentDialog } from './enrollment-dialogs'
import {
  studentLabel,
  useClassSectionNames,
  useClassSections,
  useStudentsList,
} from './lookups'

type Enrollment = components['schemas']['EnrollmentResponse']
type RosterEntry = components['schemas']['RosterEntryResponse']
type AcademicYear = components['schemas']['AcademicYearResponse']

const STATUS_OPTIONS = [
  { value: '', label: 'All statuses' },
  { value: 'ENROLLED', label: 'Enrolled' },
  { value: 'COMPLETED', label: 'Completed' },
  { value: 'WITHDRAWN', label: 'Withdrawn' },
  { value: 'TRANSFERRED', label: 'Transferred' },
]

export function EnrollmentsTab({
  year,
  canManage,
}: {
  year: AcademicYear
  canManage: boolean
}) {
  const [status, setStatus] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'manage'; enrollment: Enrollment } | null
  >(null)

  const enrollmentsQuery = useQuery({
    queryKey: ['enrollments', { yearId: year.id, status, search, page }],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/enrollments', {
        params: {
          query: {
            academic_year_id: year.id,
            status: status || undefined,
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
  const enrollments = enrollmentsQuery.data?.items ?? []
  const pageCount = pageCountOf(enrollmentsQuery.data?.total ?? 0)

  const studentsQuery = useStudentsList()
  const sectionsQuery = useClassSections()
  const sections = sectionsQuery.data ?? []
  const { names: sectionNames } = useClassSectionNames()
  const getSectionName = (sectionId: string) =>
    sectionNames.get(sectionId) ?? 'Unknown class'

  const columns: DataTableColumn<Enrollment>[] = [
    {
      key: 'student',
      header: 'Student',
      cell: (enrollment) => (
        <span className="font-medium">
          {studentLabel(studentsQuery.data, enrollment.student_id)}
        </span>
      ),
    },
    {
      key: 'enrollment_date',
      header: 'Enrolled',
      cell: (enrollment) => formatDate(enrollment.enrollment_date),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (enrollment) => <EnrollmentStatusBadge status={enrollment.status} />,
    },
    {
      key: 'notes',
      header: 'Notes',
      cell: (enrollment) => enrollment.notes ?? '—',
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (enrollment) => (
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => setDialog({ mode: 'manage', enrollment })}
        >
          {canManage ? 'Manage' : 'View'}
        </Button>
      ),
    },
  ]

  const selectedEnrollment = dialog?.mode === 'manage' ? dialog.enrollment : undefined

  return (
    <Card>
      <CardHeader>
        <CardTitle>Enrollments · {year.name}</CardTitle>
        <CardDescription>
          Students enrolled for {year.name}, grouped by enrollment status.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setDialog({ mode: 'create' })}
            >
              <Plus aria-hidden="true" />
              New enrollment
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 sm:flex-row">
          <SearchForm
            value={searchInput}
            onChange={setSearchInput}
            onSubmit={() => {
              setSearch(searchInput.trim())
              setPage(1)
            }}
            placeholder="Search by student name or number"
            ariaLabel="Search enrollments"
          />
          <Select
            aria-label="Filter by enrollment status"
            className="sm:w-52"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value)
              setPage(1)
            }}
          >
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </div>

        <DataTable
          columns={columns}
          rows={enrollments}
          getRowId={(enrollment) => enrollment.id}
          isLoading={enrollmentsQuery.isLoading || studentsQuery.isLoading}
          error={
            enrollmentsQuery.error ? getErrorMessage(enrollmentsQuery.error) : null
          }
          emptyMessage={
            status || search
              ? 'No enrollments match these filters.'
              : 'No enrollments for this year yet.'
          }
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {dialog?.mode === 'create' ? (
        <CreateEnrollmentDialog
          year={year}
          open
          onOpenChange={(open) => {
            if (!open) {
              setDialog(null)
            }
          }}
        />
      ) : null}

      {selectedEnrollment ? (
        <ManageEnrollmentDialog
          key={selectedEnrollment.id}
          enrollment={selectedEnrollment}
          studentName={studentLabel(studentsQuery.data, selectedEnrollment.student_id)}
          year={year}
          sections={sections}
          getSectionName={getSectionName}
          canManage={canManage}
          open
          onOpenChange={(open) => {
            if (!open) {
              setDialog(null)
            }
          }}
        />
      ) : null}
    </Card>
  )
}

export function UnassignedTab({
  year,
  canManage,
}: {
  year: AcademicYear
  canManage: boolean
}) {
  const [manageTarget, setManageTarget] = useState<Enrollment | null>(null)

  const enrollmentsQuery = useQuery({
    queryKey: ['enrollments', { yearId: year.id, status: 'ENROLLED' }],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/enrollments', {
        params: {
          query: { academic_year_id: year.id, status: 'ENROLLED' },
        },
      })
      return data ?? []
    },
  })
  const enrollments = enrollmentsQuery.data ?? []

  const sectionsQuery = useClassSections()
  const activeSections = (sectionsQuery.data ?? []).filter(
    (section) => section.is_active,
  )

  const rosterQueries = useQueries({
    queries: activeSections.map((section) => ({
      queryKey: ['enrollments', 'roster', section.id, year.id],
      queryFn: async () => {
        const { data } = await api.GET('/api/v1/class-sections/{section_id}/roster', {
          params: {
            path: { section_id: section.id },
            query: { academic_year_id: year.id },
          },
        })
        return data ?? []
      },
    })),
  })

  const studentsQuery = useStudentsList()
  const sectionsAllQuery = useClassSections()
  const { names: sectionNames } = useClassSectionNames()
  const getSectionName = (sectionId: string) =>
    sectionNames.get(sectionId) ?? 'Unknown class'

  const assignedEnrollmentIds = new Set<string>()
  for (const query of rosterQueries) {
    for (const entry of query.data ?? []) {
      assignedEnrollmentIds.add(entry.enrollment_id)
    }
  }

  const unassigned = enrollments.filter(
    (enrollment) => !assignedEnrollmentIds.has(enrollment.id),
  )
  const loading =
    enrollmentsQuery.isLoading ||
    sectionsQuery.isLoading ||
    studentsQuery.isLoading ||
    rosterQueries.some((query) => query.isLoading)

  const columns: DataTableColumn<Enrollment>[] = [
    {
      key: 'student',
      header: 'Student',
      cell: (enrollment) => (
        <span className="font-medium">
          {studentLabel(studentsQuery.data, enrollment.student_id)}
        </span>
      ),
    },
    {
      key: 'enrollment_date',
      header: 'Enrolled',
      cell: (enrollment) => formatDate(enrollment.enrollment_date),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (enrollment) => (
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => setManageTarget(enrollment)}
        >
          {canManage ? 'Place in class' : 'View'}
        </Button>
      ),
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Unassigned students · {year.name}</CardTitle>
        <CardDescription>
          Enrolled students with no active class placement for {year.name}. Open a
          student to place them in a class.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {activeSections.length === 0 && !sectionsQuery.isLoading ? (
          <Alert>
            <AlertDescription>
              Add and activate a class section in Academics before placing students.
            </AlertDescription>
          </Alert>
        ) : null}
        <DataTable
          columns={columns}
          rows={unassigned}
          getRowId={(enrollment) => enrollment.id}
          isLoading={loading}
          error={
            enrollmentsQuery.error
              ? getErrorMessage(enrollmentsQuery.error)
              : sectionsQuery.error
                ? getErrorMessage(sectionsQuery.error)
                : null
          }
          emptyMessage={
            enrollments.length === 0
              ? 'No enrolled students for this year.'
              : 'Every enrolled student has an active class placement.'
          }
        />
      </CardContent>

      {manageTarget ? (
        <ManageEnrollmentDialog
          key={manageTarget.id}
          enrollment={manageTarget}
          studentName={studentLabel(studentsQuery.data, manageTarget.student_id)}
          year={year}
          sections={sectionsAllQuery.data ?? []}
          getSectionName={getSectionName}
          canManage={canManage}
          open
          onOpenChange={(open) => {
            if (!open) {
              setManageTarget(null)
            }
          }}
        />
      ) : null}
    </Card>
  )
}

export function RosterTab({ year }: { year: AcademicYear }) {
  const [sectionId, setSectionId] = useState('')

  const sectionsQuery = useClassSections()
  const sections = sectionsQuery.data ?? []
  const selectedSection =
    sections.find((section) => section.id === sectionId) ??
    sections.find((section) => section.is_active) ??
    sections[0] ??
    null

  const { names: sectionNames } = useClassSectionNames()

  const rosterQuery = useQuery({
    queryKey: ['enrollments', 'roster', selectedSection?.id, year.id],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/class-sections/{section_id}/roster', {
        params: {
          path: { section_id: selectedSection?.id ?? '' },
          query: { academic_year_id: year.id },
        },
      })
      return data ?? []
    },
    enabled: selectedSection !== null,
  })
  const roster = rosterQuery.data ?? []

  const columns: DataTableColumn<RosterEntry>[] = [
    {
      key: 'admission_number',
      header: 'Admission no.',
      cell: (entry) => <span className="font-medium">{entry.admission_number}</span>,
    },
    {
      key: 'name',
      header: 'Name',
      cell: (entry) => (
        <Link
          to={`/app/students/${entry.student_id}`}
          className="font-medium text-primary hover:underline"
        >
          {entry.first_name} {entry.last_name}
        </Link>
      ),
    },
    {
      key: 'placement_start_date',
      header: 'In class since',
      cell: (entry) => formatDate(entry.placement_start_date),
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Class roster</CardTitle>
        <CardDescription>
          Students with an active class placement in {year.name}.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <Select
            aria-label="Choose a class section"
            className="sm:w-72"
            value={selectedSection?.id ?? ''}
            onChange={(event) => setSectionId(event.target.value)}
            disabled={sections.length === 0}
          >
            {sections.length === 0 ? (
              <option value="">
                {sectionsQuery.isLoading ? 'Loading classes...' : 'No class sections'}
              </option>
            ) : null}
            {sections.map((section) => (
              <option key={section.id} value={section.id}>
                {sectionNames.get(section.id) ?? section.name}
                {section.is_active ? '' : ' (inactive)'}
              </option>
            ))}
          </Select>
          {selectedSection ? (
            <p className="text-sm text-muted-foreground">
              {roster.length}
              {selectedSection.capacity != null
                ? ` of ${selectedSection.capacity} seats filled`
                : ' students placed'}
            </p>
          ) : null}
        </div>

        {!sectionsQuery.isLoading && sections.length === 0 ? (
          <Alert>
            <AlertDescription>
              Add a class section in Academics to see its roster.
            </AlertDescription>
          </Alert>
        ) : null}

        <DataTable
          columns={columns}
          rows={roster}
          getRowId={(entry) => entry.placement_id}
          isLoading={sectionsQuery.isLoading || rosterQuery.isLoading}
          error={rosterQuery.error ? getErrorMessage(rosterQuery.error) : null}
          emptyMessage="No students are placed in this class for this year."
        />
      </CardContent>
    </Card>
  )
}
