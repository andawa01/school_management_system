import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { Link } from 'react-router-dom'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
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
import {
  useClassSectionNames,
  useClassSections,
  useSubjectsList,
} from '@/features/enrollment/lookups'
import { formatDate } from '@/lib/format'

import { OperationalStatusBadge, WorkflowStatusBadge } from './assessment-badges'
import { useYearTerms } from './assessment-lookups'
import {
  ASSESSMENT_WORKFLOW_STATUS_VALUES,
  formatAssessmentType,
} from './assessment-rules'
import { AssessmentFormDialog } from './assessment-form-dialog'

type Assessment = components['schemas']['AssessmentResponse']
type AcademicYear = components['schemas']['AcademicYearResponse']
type WorkflowStatus = '' | (typeof ASSESSMENT_WORKFLOW_STATUS_VALUES)[number]

export function AssessmentsTab({ year }: { year: AcademicYear }) {
  const { user } = useAuth()
  const canCreate = user?.permissions.includes('assessments.create') ?? false

  const [termId, setTermId] = useState('')
  const [classId, setClassId] = useState('')
  const [subjectId, setSubjectId] = useState('')
  const [workflowStatus, setWorkflowStatus] = useState<WorkflowStatus>('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [createOpen, setCreateOpen] = useState(false)

  const termsQuery = useYearTerms(year.id)
  const sectionsQuery = useClassSections()
  const subjectsQuery = useSubjectsList()
  const { names: sectionNames } = useClassSectionNames()
  const terms = termsQuery.data ?? []
  const sections = sectionsQuery.data ?? []
  const subjects = subjectsQuery.data ?? []

  const assessmentsQuery = useQuery({
    queryKey: [
      'assessments',
      year.id,
      termId,
      classId,
      subjectId,
      workflowStatus,
      search,
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/assessments', {
        params: {
          query: {
            academic_year_id: year.id,
            academic_term_id: termId || undefined,
            class_section_id: classId || undefined,
            subject_id: subjectId || undefined,
            workflow_status: workflowStatus || undefined,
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
  const assessments = assessmentsQuery.data?.items ?? []
  const pageCount = pageCountOf(assessmentsQuery.data?.total ?? 0)

  const hasFilters =
    termId !== '' || classId !== '' || subjectId !== '' || workflowStatus !== ''

  const columns: DataTableColumn<Assessment>[] = [
    {
      key: 'date',
      header: 'Date',
      cell: (assessment) => (
        <span className="font-medium">{formatDate(assessment.assessment_date)}</span>
      ),
    },
    {
      key: 'title',
      header: 'Title',
      cell: (assessment) => (
        <Link
          to={`/app/assessments/${assessment.id}`}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {assessment.title}
        </Link>
      ),
    },
    {
      key: 'type',
      header: 'Type',
      cell: (assessment) => formatAssessmentType(assessment.assessment_type),
    },
    {
      key: 'class',
      header: 'Class',
      cell: (assessment) =>
        sectionNames.get(assessment.class_section_id) ?? 'Unknown class',
    },
    {
      key: 'subject',
      header: 'Subject',
      cell: (assessment) => {
        const subject = subjects.find((item) => item.id === assessment.subject_id)
        return subject ? `${subject.code} · ${subject.name}` : 'Unknown subject'
      },
    },
    {
      key: 'marks',
      header: 'Max marks',
      cell: (assessment) => assessment.maximum_marks,
    },
    {
      key: 'weight',
      header: 'Weight',
      cell: (assessment) =>
        assessment.weight_percentage === null
          ? '—'
          : `${assessment.weight_percentage}%`,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (assessment) => (
        <div className="flex flex-wrap gap-1">
          <WorkflowStatusBadge status={assessment.workflow_status} />
          {assessment.operational_status !== 'OPEN' ? (
            <OperationalStatusBadge status={assessment.operational_status} />
          ) : null}
        </div>
      ),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (assessment) => (
        <Button variant="outline" size="sm" asChild>
          <Link to={`/app/assessments/${assessment.id}`}>Open</Link>
        </Button>
      ),
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Assessments · {year.name}</CardTitle>
        <CardDescription>
          Assessments for each class and subject. Teachers see only their assigned
          classes and subjects.
        </CardDescription>
        {canCreate ? (
          <CardAction>
            <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus aria-hidden="true" />
              New assessment
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 lg:flex-row lg:flex-wrap">
          <Select
            aria-label="Filter by term"
            className="lg:w-48"
            value={termId}
            onChange={(event) => {
              setTermId(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All terms</option>
            {terms.map((term) => (
              <option key={term.id} value={term.id}>
                Term {term.term_number} · {term.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by class"
            className="lg:w-56"
            value={classId}
            onChange={(event) => {
              setClassId(event.target.value)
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
          <Select
            aria-label="Filter by subject"
            className="lg:w-56"
            value={subjectId}
            onChange={(event) => {
              setSubjectId(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All subjects</option>
            {subjects.map((subject) => (
              <option key={subject.id} value={subject.id}>
                {subject.code} · {subject.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by workflow status"
            className="lg:w-44"
            value={workflowStatus}
            onChange={(event) => {
              setWorkflowStatus(event.target.value as WorkflowStatus)
              setPage(1)
            }}
          >
            <option value="">All statuses</option>
            <option value="NOT_SUBMITTED">Not submitted</option>
            <option value="SUBMITTED">Submitted</option>
            <option value="RETURNED">Returned</option>
            <option value="APPROVED">Approved</option>
            <option value="PUBLISHED">Published</option>
          </Select>
          {hasFilters ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setTermId('')
                setClassId('')
                setSubjectId('')
                setWorkflowStatus('')
                setSearchInput('')
                setSearch('')
                setPage(1)
              }}
            >
              Clear filters
            </Button>
          ) : null}
        </div>

        <SearchForm
          value={searchInput}
          onChange={setSearchInput}
          onSubmit={() => {
            setSearch(searchInput.trim())
            setPage(1)
          }}
          placeholder="Search by title, subject or class"
          ariaLabel="Search assessments"
        />

        <DataTable
          columns={columns}
          rows={assessments}
          getRowId={(assessment) => assessment.id}
          isLoading={
            assessmentsQuery.isLoading ||
            sectionsQuery.isLoading ||
            subjectsQuery.isLoading
          }
          error={
            assessmentsQuery.error
              ? getErrorMessage(assessmentsQuery.error)
              : termsQuery.error
                ? getErrorMessage(termsQuery.error)
                : null
          }
          emptyMessage={
            hasFilters || search
              ? 'No assessments match these filters.'
              : 'No assessments yet. Create one to start entering marks.'
          }
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {createOpen ? (
        <AssessmentFormDialog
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
