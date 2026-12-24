import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Pencil } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { DetailItem, DetailList } from '@/components/detail-list'
import { PageHeader } from '@/components/page-header'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { useAuth } from '@/features/auth/use-auth'
import { useClassSectionNames, useSubjectsList } from '@/features/enrollment/lookups'
import { formatDate, formatDateTime } from '@/lib/format'

import { OperationalStatusBadge, WorkflowStatusBadge } from './assessment-badges'
import { AssessmentFormDialog } from './assessment-form-dialog'
import { useAllTerms, useGradingScale } from './assessment-lookups'
import { AssessmentReviewDialog } from './assessment-review-dialog'
import {
  canReviewAssessment,
  formatAssessmentType,
  isReviewRole,
} from './assessment-rules'
import { MarksEntryGrid, type MarksRow } from './marks-entry-grid'
import { ResultCorrectionDialog } from './result-correction-dialog'

type ExamResult = components['schemas']['ExamResultResponse']

export function AssessmentDetailPage() {
  const { assessmentId } = useParams()
  const id = assessmentId ?? ''
  const queryClient = useQueryClient()
  const { user } = useAuth()

  const canCreate = user?.permissions.includes('assessments.create') ?? false
  const canEnter = user?.permissions.includes('results.enter') ?? false
  const canSubmit = user?.permissions.includes('results.submit') ?? false
  const canPublish = user?.permissions.includes('results.publish') ?? false
  const canRequestCorrection =
    user?.permissions.includes('results.correct.request') ?? false

  const [editOpen, setEditOpen] = useState(false)
  const [reviewOpen, setReviewOpen] = useState(false)
  const [actionTarget, setActionTarget] = useState<'submit' | 'publish' | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [correctionTarget, setCorrectionTarget] = useState<ExamResult | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const assessmentQuery = useQuery({
    queryKey: ['assessments', 'detail', id],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/assessments/{assessment_id}', {
        params: { path: { assessment_id: id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: Boolean(id),
  })
  const assessment = assessmentQuery.data

  const resultsQuery = useQuery({
    queryKey: ['assessments', 'detail', id, 'results', search, page],
    queryFn: async () => {
      const { data, response } = await api.GET(
        '/api/v1/assessments/{assessment_id}/results',
        {
          params: {
            path: { assessment_id: id },
            query: {
              search: search || undefined,
              page,
              page_size: PAGE_SIZE,
            },
          },
        },
      )
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
    enabled: Boolean(assessment),
  })
  const results = resultsQuery.data?.items ?? []
  const pageCount = pageCountOf(resultsQuery.data?.total ?? 0)

  const scaleQuery = useGradingScale(
    assessment?.grading_scale_id ?? '',
    Boolean(assessment),
  )

  const { years, terms, isLoading: termsLoading, error: termsError } = useAllTerms()
  const term = assessment
    ? terms.find((item) => item.id === assessment.academic_term_id)
    : undefined
  const year = term
    ? (years.find((item) => item.id === term.academic_year_id) ?? null)
    : null

  const subjectsQuery = useSubjectsList(Boolean(assessment))
  const { names: sectionNames } = useClassSectionNames()

  const enterable = Boolean(
    assessment &&
    canEnter &&
    assessment.operational_status === 'OPEN' &&
    (assessment.workflow_status === 'NOT_SUBMITTED' ||
      assessment.workflow_status === 'RETURNED'),
  )
  const canSubmitNow = Boolean(
    assessment &&
    canSubmit &&
    assessment.operational_status !== 'CANCELLED' &&
    (assessment.workflow_status === 'NOT_SUBMITTED' ||
      assessment.workflow_status === 'RETURNED'),
  )
  const correctionsAllowed = Boolean(
    assessment &&
    canRequestCorrection &&
    (assessment.workflow_status === 'APPROVED' ||
      assessment.workflow_status === 'PUBLISHED'),
  )

  const rosterQuery = useQuery({
    queryKey: [
      'assessments',
      'roster',
      assessment?.class_section_id,
      term?.academic_year_id,
    ],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/class-sections/{section_id}/roster', {
        params: {
          path: { section_id: assessment?.class_section_id ?? '' },
          query: { academic_year_id: term?.academic_year_id ?? '' },
        },
      })
      return data ?? []
    },
    enabled: Boolean(assessment && term && enterable),
  })
  const roster = rosterQuery.data ?? []

  const correctionsQuery = useQuery({
    queryKey: ['results', 'corrections', 'pending', id],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/results/corrections', {
        params: { query: { assessment_id: id, status: 'PENDING' } },
      })
      return data ?? []
    },
    enabled: correctionsAllowed,
  })
  const pendingResultIds = new Set(
    (correctionsQuery.data ?? []).map((item) => item.exam_result_id),
  )

  const actionMutation = useMutation({
    mutationFn: async (type: 'submit' | 'publish') => {
      const path =
        type === 'submit'
          ? '/api/v1/assessments/{assessment_id}/submit'
          : '/api/v1/assessments/{assessment_id}/publish'
      const { data } = await api.POST(path, {
        params: { path: { assessment_id: id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (_, type) => {
      void queryClient.invalidateQueries({ queryKey: ['assessments'] })
      void queryClient.invalidateQueries({ queryKey: ['results'] })
      toast.success(type === 'submit' ? 'Results submitted.' : 'Results published.')
      setActionTarget(null)
      setActionError(null)
    },
    onError: (error) => {
      setActionError(getErrorMessage(error))
      toast.error(getErrorMessage(error))
    },
  })

  const backButton = (
    <Button variant="outline" size="sm" asChild>
      <Link to="/app/assessments">
        <ArrowLeft aria-hidden="true" />
        Back to assessments
      </Link>
    </Button>
  )

  if (assessmentQuery.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Assessment" description="Loading assessment..." />
      </div>
    )
  }

  if (assessmentQuery.error || !assessment) {
    return (
      <div className="space-y-6">
        <PageHeader title="Assessment" actions={backButton} />
        <Alert variant="destructive">
          <AlertTitle>Could not load the assessment</AlertTitle>
          <AlertDescription>
            {assessmentQuery.error
              ? getErrorMessage(assessmentQuery.error)
              : 'The assessment does not exist.'}
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  const maximumMarks = assessment.maximum_marks
  const className = sectionNames.get(assessment.class_section_id) ?? 'Class'
  const subject = (subjectsQuery.data ?? []).find(
    (item) => item.id === assessment.subject_id,
  )
  const subjectLabel = subject ? `${subject.code} · ${subject.name}` : 'Subject'
  const editable =
    assessment.workflow_status === 'NOT_SUBMITTED' ||
    assessment.workflow_status === 'RETURNED'
  const reviewable = Boolean(
    user &&
    assessment.workflow_status === 'SUBMITTED' &&
    canReviewAssessment(user, assessment.submitted_by),
  )
  const selfSubmitted = Boolean(
    user &&
    assessment.workflow_status === 'SUBMITTED' &&
    isReviewRole(user) &&
    assessment.submitted_by === user.id,
  )

  const rows: MarksRow[] = []
  const seen = new Set<string>()
  for (const entry of roster) {
    seen.add(entry.student_id)
    rows.push({
      student_id: entry.student_id,
      admission_number: entry.admission_number,
      first_name: entry.first_name,
      last_name: entry.last_name,
      result: results.find((result) => result.student_id === entry.student_id),
    })
  }
  for (const result of results) {
    if (!seen.has(result.student_id)) {
      rows.push({
        student_id: result.student_id,
        admission_number: result.admission_number,
        first_name: result.first_name,
        last_name: result.last_name,
        result,
      })
    }
  }

  const columns: DataTableColumn<ExamResult>[] = [
    {
      key: 'student',
      header: 'Student',
      cell: (result) => (
        <span className="font-medium">
          {result.first_name} {result.last_name}
        </span>
      ),
    },
    {
      key: 'admission_number',
      header: 'Admission no.',
      cell: (result) => result.admission_number,
    },
    {
      key: 'marks',
      header: 'Marks',
      cell: (result) => `${result.marks_obtained} / ${maximumMarks}`,
    },
    {
      key: 'grade',
      header: 'Grade',
      cell: (result) => result.grade_snapshot ?? '—',
    },
    {
      key: 'points',
      header: 'Points',
      cell: (result) => result.points_snapshot ?? '—',
    },
    {
      key: 'remarks',
      header: 'Remarks',
      cell: (result) => result.remarks ?? '—',
    },
  ]

  if (correctionsAllowed) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (result) => {
        if (pendingResultIds.has(result.id)) {
          return (
            <span className="text-xs text-muted-foreground">Correction pending</span>
          )
        }
        return (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setCorrectionTarget(result)}
          >
            Request correction
          </Button>
        )
      },
    })
  }

  const resultsDescription = () => {
    if (assessment.workflow_status === 'PUBLISHED') {
      return 'Results are published. Published results cannot be edited. Use correction requests to change a mark.'
    }
    if (assessment.workflow_status === 'APPROVED') {
      return 'Results are approved. A school administrator can publish them. Use correction requests to change a mark.'
    }
    if (assessment.workflow_status === 'SUBMITTED') {
      return 'Results are submitted and closed for entry. A different school administrator or head teacher must review them.'
    }
    if (assessment.workflow_status === 'RETURNED') {
      return enterable
        ? 'The reviewer returned these results. Correct the marks and submit them again.'
        : `The reviewer returned these results for correction. Result entry is not open because the assessment status is ${assessment.operational_status.toLowerCase()}.`
    }
    return enterable
      ? 'Enter marks for the students placed in this class on the assessment date.'
      : `Result entry is not open because the assessment status is ${assessment.operational_status.toLowerCase()}.`
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={assessment.title}
        description={`${className} · ${subjectLabel}`}
        actions={
          <>
            {backButton}
            {canCreate && editable && year ? (
              <Button variant="outline" size="sm" onClick={() => setEditOpen(true)}>
                <Pencil aria-hidden="true" />
                Edit assessment
              </Button>
            ) : null}
            {canSubmitNow ? (
              <Button
                size="sm"
                onClick={() => {
                  setActionError(null)
                  setActionTarget('submit')
                }}
              >
                Submit results
              </Button>
            ) : null}
            {reviewable ? (
              <Button size="sm" onClick={() => setReviewOpen(true)}>
                Review results
              </Button>
            ) : null}
            {assessment.workflow_status === 'APPROVED' && canPublish ? (
              <Button
                size="sm"
                onClick={() => {
                  setActionError(null)
                  setActionTarget('publish')
                }}
              >
                Publish results
              </Button>
            ) : null}
          </>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Assessment details</CardTitle>
          <CardDescription>
            One assessment for a class and subject inside an academic term.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DetailList>
            <DetailItem label="Class">{className}</DetailItem>
            <DetailItem label="Subject">{subjectLabel}</DetailItem>
            <DetailItem label="Term">
              {term ? `Term ${term.term_number} · ${term.name}` : '—'}
            </DetailItem>
            <DetailItem label="Assessment date">
              {formatDate(assessment.assessment_date)}
            </DetailItem>
            <DetailItem label="Type">
              {formatAssessmentType(assessment.assessment_type)}
            </DetailItem>
            <DetailItem label="Maximum marks">{maximumMarks}</DetailItem>
            <DetailItem label="Weight">
              {assessment.weight_percentage === null
                ? '—'
                : `${assessment.weight_percentage}%`}
            </DetailItem>
            <DetailItem label="Grading scale">
              {scaleQuery.data
                ? `${scaleQuery.data.name} (v${scaleQuery.data.version})`
                : '—'}
            </DetailItem>
            <DetailItem label="Assessment status">
              <OperationalStatusBadge status={assessment.operational_status} />
            </DetailItem>
            <DetailItem label="Workflow status">
              <WorkflowStatusBadge status={assessment.workflow_status} />
            </DetailItem>
            <DetailItem label="Submitted">
              {formatDateTime(assessment.submitted_at)}
            </DetailItem>
            <DetailItem label="Reviewed">
              {formatDateTime(assessment.reviewed_at)}
            </DetailItem>
            <DetailItem label="Returned">
              {formatDateTime(assessment.returned_at)}
            </DetailItem>
            <DetailItem label="Published">
              {formatDateTime(assessment.published_at)}
            </DetailItem>
            <DetailItem label="Review comment" className="sm:col-span-2 lg:col-span-3">
              {assessment.review_comment ?? '—'}
            </DetailItem>
          </DetailList>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Marks and results</CardTitle>
          <CardDescription>{resultsDescription()}</CardDescription>
        </CardHeader>
        <CardContent>
          {resultsQuery.error ? (
            <Alert variant="destructive" className="mb-3">
              <AlertDescription>{getErrorMessage(resultsQuery.error)}</AlertDescription>
            </Alert>
          ) : null}
          {termsError ? (
            <Alert variant="destructive" className="mb-3">
              <AlertDescription>{getErrorMessage(termsError)}</AlertDescription>
            </Alert>
          ) : null}
          {selfSubmitted ? (
            <Alert className="mb-3">
              <AlertDescription>
                You submitted these results. A different school administrator or head
                teacher must review them.
              </AlertDescription>
            </Alert>
          ) : null}

          {enterable ? (
            termsLoading ? (
              <p className="text-sm text-muted-foreground">Loading students...</p>
            ) : !term ? (
              <Alert>
                <AlertDescription>
                  The academic term for this assessment was not found. Result entry
                  needs the academic year and term of the assessment.
                </AlertDescription>
              </Alert>
            ) : rosterQuery.isLoading || resultsQuery.isLoading ? (
              <p className="text-sm text-muted-foreground">Loading students...</p>
            ) : rosterQuery.error ? (
              <Alert variant="destructive">
                <AlertDescription>
                  Could not load the class roster: {getErrorMessage(rosterQuery.error)}
                </AlertDescription>
              </Alert>
            ) : (
              <MarksEntryGrid
                key={`${assessment.id}-${assessment.workflow_status}-${maximumMarks}`}
                assessmentId={assessment.id}
                maximumMarks={maximumMarks}
                scale={scaleQuery.data ?? null}
                rows={rows}
              />
            )
          ) : resultsQuery.isLoading ? (
            <p className="text-sm text-muted-foreground">Loading results...</p>
          ) : (
            <div className="space-y-4">
              <SearchForm
                value={searchInput}
                onChange={setSearchInput}
                onSubmit={() => {
                  setSearch(searchInput.trim())
                  setPage(1)
                }}
                placeholder="Search by student name or number"
                ariaLabel="Search assessment results"
              />
              <DataTable
                columns={columns}
                rows={results}
                getRowId={(result) => result.id}
                emptyMessage="No marks have been entered for this assessment yet."
                page={page}
                pageCount={pageCount}
                onPageChange={setPage}
              />
            </div>
          )}
        </CardContent>
      </Card>

      {editOpen && year ? (
        <AssessmentFormDialog
          key={assessment.id}
          year={year}
          assessment={assessment}
          open
          onOpenChange={(open) => {
            if (!open) {
              setEditOpen(false)
            }
          }}
        />
      ) : null}

      {reviewOpen ? (
        <AssessmentReviewDialog
          key={`${assessment.id}-${assessment.updated_at}`}
          assessment={assessment}
          open
          onOpenChange={(open) => {
            if (!open) {
              setReviewOpen(false)
            }
          }}
        />
      ) : null}

      {correctionTarget ? (
        <ResultCorrectionDialog
          key={correctionTarget.id}
          result={correctionTarget}
          maximumMarks={maximumMarks}
          open
          onOpenChange={(open) => {
            if (!open) {
              setCorrectionTarget(null)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={actionTarget !== null}
        onOpenChange={(open) => {
          if (!open) {
            setActionTarget(null)
            setActionError(null)
          }
        }}
        title={actionTarget === 'submit' ? 'Submit results' : 'Publish results'}
        description={
          actionTarget === 'submit'
            ? `Submit results for ${assessment.title}? After submission you cannot edit the marks. A different school administrator or head teacher must review the results.`
            : `Publish results for ${assessment.title}? Published results appear in the published results view and report cards. Publishing sends a notification.`
        }
        confirmLabel={actionTarget === 'submit' ? 'Submit results' : 'Publish results'}
        onConfirm={() => {
          if (actionTarget) {
            actionMutation.mutate(actionTarget)
          }
        }}
        isPending={actionMutation.isPending}
        error={actionError}
      />
    </div>
  )
}
