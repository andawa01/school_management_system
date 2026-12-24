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
import { Select } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { useAuth } from '@/features/auth/use-auth'
import { formatDate, formatEnumLabel } from '@/lib/format'

import { PromotionStatusBadge } from './enrollment-badges'
import {
  sectionLabel,
  studentLabel,
  useAcademicYears,
  useClassSections,
  useStudentsList,
} from './lookups'

type PromotionDecision = components['schemas']['PromotionDecisionResponse']
type AcademicYear = components['schemas']['AcademicYearResponse']
type GradeLevel = components['schemas']['GradeLevelResponse']

const DECISIONS = ['PROMOTE', 'REPEAT', 'TRANSFER', 'WITHDRAW', 'UNASSIGNED'] as const
type DecisionType = (typeof DECISIONS)[number]

const DECISION_HINTS: Record<DecisionType, string> = {
  PROMOTE: 'Creates the next year enrollment in a class of the next grade level.',
  REPEAT: 'Creates the next year enrollment in a class of the same grade level.',
  TRANSFER: 'Closes the current enrollment as transferred. No next year enrollment.',
  WITHDRAW: 'Closes the current enrollment as withdrawn. No next year enrollment.',
  UNASSIGNED: 'Creates the next year enrollment with no class placement.',
}

const proposeSchema = z
  .object({
    student_id: z.string().min(1, 'Choose a student.'),
    target_academic_year_id: z.string().min(1, 'Choose a target academic year.'),
    decision: z.enum(DECISIONS),
    target_class_section_id: z.string(),
    notes: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
  })
  .refine(
    (values) =>
      values.decision !== 'PROMOTE' && values.decision !== 'REPEAT'
        ? true
        : values.target_class_section_id !== '',
    {
      message: 'Choose a target class section for this decision.',
      path: ['target_class_section_id'],
    },
  )

type ProposeValues = z.infer<typeof proposeSchema>

function ProposeDialog({
  sourceYear,
  years,
  sections,
  grades,
  open,
  onOpenChange,
}: {
  sourceYear: AcademicYear
  years: AcademicYear[]
  sections: components['schemas']['ClassSectionResponse'][]
  grades: GradeLevel[]
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const studentsQuery = useStudentsList()
  const students = studentsQuery.data ?? []
  const targetYears = years.filter((year) => year.id !== sourceYear.id)

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<ProposeValues>({
    resolver: zodResolver(proposeSchema),
    defaultValues: {
      student_id: '',
      target_academic_year_id: targetYears[0]?.id ?? '',
      decision: 'PROMOTE',
      target_class_section_id: '',
      notes: '',
    },
  })
  const decision = watch('decision')
  const needsSection = decision === 'PROMOTE' || decision === 'REPEAT'

  const mutation = useMutation({
    mutationFn: async (values: ProposeValues) => {
      const { data } = await api.POST('/api/v1/promotions', {
        body: {
          student_id: values.student_id,
          source_academic_year_id: sourceYear.id,
          target_academic_year_id: values.target_academic_year_id,
          decision: values.decision,
          target_class_section_id: needsSection ? values.target_class_section_id : null,
          notes: values.notes || null,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['enrollments', 'promotions'] })
      toast.success('Promotion decision proposed.')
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
          <DialogTitle>Propose promotion decision</DialogTitle>
          <DialogDescription>
            Source year is {sourceYear.name}. A different administrator must review this
            decision. No student is promoted without an approved decision.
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
            htmlFor="promotion-student"
            error={errors.student_id?.message}
            hint="The student must be enrolled in the source year and not yet enrolled in the target year."
            required
          >
            <Select id="promotion-student" autoFocus {...register('student_id')}>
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
            label="Target academic year"
            htmlFor="promotion-target-year"
            error={errors.target_academic_year_id?.message}
            required
          >
            <Select id="promotion-target-year" {...register('target_academic_year_id')}>
              <option value="">
                {targetYears.length === 0
                  ? 'Add another academic year first'
                  : 'Choose target year'}
              </option>
              {targetYears.map((year) => (
                <option key={year.id} value={year.id}>
                  {year.name}
                </option>
              ))}
            </Select>
          </FormField>

          <FormField
            label="Decision"
            htmlFor="promotion-decision"
            error={errors.decision?.message}
            hint={DECISION_HINTS[decision]}
            required
          >
            <Select id="promotion-decision" {...register('decision')}>
              {DECISIONS.map((value) => (
                <option key={value} value={value}>
                  {formatEnumLabel(value)}
                </option>
              ))}
            </Select>
          </FormField>

          {needsSection ? (
            <FormField
              label="Target class section"
              htmlFor="promotion-section"
              error={errors.target_class_section_id?.message}
              hint={
                decision === 'PROMOTE'
                  ? 'Must be in the next grade level.'
                  : 'Must be in the same grade level.'
              }
              required
            >
              <Select id="promotion-section" {...register('target_class_section_id')}>
                <option value="">Choose a class section</option>
                {sections.map((section) => (
                  <option key={section.id} value={section.id}>
                    {sectionLabel(section, grades)}
                  </option>
                ))}
              </Select>
            </FormField>
          ) : null}

          <FormField
            label="Notes"
            htmlFor="promotion-notes"
            error={errors.notes?.message}
          >
            <Textarea id="promotion-notes" rows={2} {...register('notes')} />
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
              Propose decision
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

const reviewSchema = z.object({
  review_notes: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
})

type ReviewValues = z.infer<typeof reviewSchema>

function ReviewDialog({
  decision,
  studentName,
  open,
  onOpenChange,
}: {
  decision: PromotionDecision
  studentName: string
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ReviewValues>({
    resolver: zodResolver(reviewSchema),
    defaultValues: { review_notes: '' },
  })

  const mutation = useMutation({
    mutationFn: async (args: { approve: boolean; review_notes: string | null }) => {
      const { data } = await api.POST('/api/v1/promotions/{decision_id}/review', {
        params: { path: { decision_id: decision.id } },
        body: args,
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (_, args) => {
      void queryClient.invalidateQueries({ queryKey: ['enrollments'] })
      toast.success(
        args.approve ? 'Promotion decision approved.' : 'Promotion decision rejected.',
      )
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const submit = (approve: boolean) =>
    handleSubmit((values) =>
      mutation.mutate({
        approve,
        review_notes: values.review_notes || null,
      }),
    )()

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Review promotion decision</DialogTitle>
          <DialogDescription>
            {studentName} · {formatEnumLabel(decision.decision)}.{' '}
            {decision.decision === 'TRANSFER' || decision.decision === 'WITHDRAW'
              ? 'Approval closes the current enrollment.'
              : 'Approval creates the next year enrollment.'}
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={(event) => {
            event.preventDefault()
          }}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          <FormField
            label="Review notes"
            htmlFor="review-notes"
            error={errors.review_notes?.message}
          >
            <Textarea
              id="review-notes"
              rows={3}
              autoFocus
              {...register('review_notes')}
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
            <Button
              type="button"
              variant="destructive"
              onClick={() => void submit(false)}
              disabled={mutation.isPending}
            >
              Reject
            </Button>
            <Button
              type="button"
              onClick={() => void submit(true)}
              disabled={mutation.isPending}
            >
              {mutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : null}
              Approve
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function PromotionsTab({
  year,
  canPromote,
}: {
  year: AcademicYear
  canPromote: boolean
}) {
  const { user } = useAuth()
  const yearsQuery = useAcademicYears()
  const years = yearsQuery.data ?? []
  const sortedYears = [...years].sort((a, b) =>
    a.start_date.localeCompare(b.start_date),
  )
  const nextYear = sortedYears.find((row) => row.start_date > year.start_date) ?? null

  const [targetYearId, setTargetYearId] = useState('')
  const [status, setStatus] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [proposeOpen, setProposeOpen] = useState(false)
  const [reviewTarget, setReviewTarget] = useState<PromotionDecision | null>(null)

  const targetYears = years.filter((row) => row.id !== year.id)
  const targetYearIdValue =
    targetYearId && targetYears.some((row) => row.id === targetYearId)
      ? targetYearId
      : (nextYear?.id ?? '')

  const decisionsQuery = useQuery({
    queryKey: [
      'enrollments',
      'promotions',
      year.id,
      targetYearIdValue,
      status,
      search,
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/promotions', {
        params: {
          query: {
            source_academic_year_id: year.id,
            target_academic_year_id: targetYearIdValue || undefined,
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
  const decisions = decisionsQuery.data?.items ?? []
  const pageCount = pageCountOf(decisionsQuery.data?.total ?? 0)

  const studentsQuery = useStudentsList()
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
  const sectionNames = new Map(
    sections.map((section) => [section.id, sectionLabel(section, grades)]),
  )
  const yearNames = new Map(years.map((row) => [row.id, row.name]))

  const columns: DataTableColumn<PromotionDecision>[] = [
    {
      key: 'student',
      header: 'Student',
      cell: (decision) => (
        <span className="font-medium">
          {studentLabel(studentsQuery.data, decision.student_id)}
        </span>
      ),
    },
    {
      key: 'decision',
      header: 'Decision',
      cell: (decision) => formatEnumLabel(decision.decision),
    },
    {
      key: 'target',
      header: 'Target',
      cell: (decision) =>
        decision.target_class_section_id
          ? (sectionNames.get(decision.target_class_section_id) ?? 'Unknown class')
          : decision.decision === 'UNASSIGNED'
            ? 'No class placement'
            : '—',
    },
    {
      key: 'status',
      header: 'Status',
      cell: (decision) => <PromotionStatusBadge status={decision.status} />,
    },
    {
      key: 'reviewed_at',
      header: 'Reviewed',
      cell: (decision) =>
        decision.reviewed_at ? formatDate(decision.reviewed_at.slice(0, 10)) : '—',
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (decision) => {
        if (!canPromote || decision.status !== 'PROPOSED') {
          return null
        }
        const ownProposal = decision.proposed_by_user_id === user?.id
        return (
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={ownProposal}
            title={
              ownProposal
                ? 'A different administrator must review this decision.'
                : undefined
            }
            onClick={() => setReviewTarget(decision)}
          >
            Review
          </Button>
        )
      },
    },
  ]

  return (
    <Card>
      <CardHeader>
        <CardTitle>Promotion decisions · {year.name}</CardTitle>
        <CardDescription>
          Propose annual promotion decisions and review them. A different administrator
          with the promote permission must approve or reject each decision.
        </CardDescription>
        {canPromote ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setProposeOpen(true)}
              disabled={targetYears.length === 0}
            >
              <Plus aria-hidden="true" />
              Propose decision
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 sm:flex-row">
          <Select
            aria-label="Filter by target academic year"
            className="sm:w-56"
            value={targetYearIdValue}
            onChange={(event) => {
              setTargetYearId(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All target years</option>
            {targetYears.map((row) => (
              <option key={row.id} value={row.id}>
                {row.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by decision status"
            className="sm:w-44"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All statuses</option>
            <option value="PROPOSED">Proposed</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
          </Select>
        </div>

        {!yearsQuery.isLoading && targetYears.length === 0 ? (
          <Alert>
            <AlertDescription>
              Add another academic year in Academics before proposing promotion
              decisions.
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
          placeholder="Search by student name or number"
          ariaLabel="Search promotion decisions"
        />
        <DataTable
          columns={columns}
          rows={decisions}
          getRowId={(decision) => decision.id}
          isLoading={decisionsQuery.isLoading || studentsQuery.isLoading}
          error={
            decisionsQuery.error
              ? getErrorMessage(decisionsQuery.error)
              : yearsQuery.error
                ? getErrorMessage(yearsQuery.error)
                : null
          }
          emptyMessage="No promotion decisions match these filters."
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
        <p className="text-xs text-muted-foreground">
          Target year: {yearNames.get(targetYearIdValue) ?? 'not chosen'}. Source
          decisions never promote a student automatically.
        </p>
      </CardContent>

      {proposeOpen ? (
        <ProposeDialog
          sourceYear={year}
          years={years}
          sections={sections}
          grades={grades}
          open
          onOpenChange={(open) => {
            if (!open) {
              setProposeOpen(false)
            }
          }}
        />
      ) : null}

      {reviewTarget ? (
        <ReviewDialog
          key={reviewTarget.id}
          decision={reviewTarget}
          studentName={studentLabel(studentsQuery.data, reviewTarget.student_id)}
          open
          onOpenChange={(open) => {
            if (!open) {
              setReviewTarget(null)
            }
          }}
        />
      ) : null}
    </Card>
  )
}
