import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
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
import { ResultCorrectionStatusBadge } from '@/features/assessments/assessment-badges'
import { canReviewResultCorrection } from '@/features/assessments/assessment-rules'
import { useAuth } from '@/features/auth/use-auth'
import { formatDateTime } from '@/lib/format'

type ResultCorrection = components['schemas']['ResultCorrectionResponse']
type CorrectionStatus = '' | 'PENDING' | 'APPROVED' | 'REJECTED'

const reviewSchema = z.object({
  review_comment: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
})

type ReviewValues = z.infer<typeof reviewSchema>

function ReviewDialog({
  correction,
  open,
  onOpenChange,
}: {
  correction: ResultCorrection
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
    defaultValues: { review_comment: '' },
  })

  const mutation = useMutation({
    mutationFn: async (args: { approve: boolean; review_comment: string | null }) => {
      const { data } = await api.POST(
        '/api/v1/results/corrections/{correction_id}/review',
        {
          params: { path: { correction_id: correction.id } },
          body: args,
        },
      )
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (_, args) => {
      void queryClient.invalidateQueries({ queryKey: ['results'] })
      void queryClient.invalidateQueries({ queryKey: ['assessments'] })
      toast.success(
        args.approve ? 'Result correction approved.' : 'Result correction rejected.',
      )
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const submit = (approve: boolean) =>
    handleSubmit((values) =>
      mutation.mutate({ approve, review_comment: values.review_comment || null }),
    )()

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Review result correction</DialogTitle>
          <DialogDescription>
            Change {correction.original_marks} to {correction.proposed_marks} marks.
            Approval changes the result and saves a revision. You cannot review your own
            request.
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

          <div className="space-y-1 rounded-md border p-3 text-sm">
            <p>
              <span className="text-muted-foreground">Reason:</span> {correction.reason}
            </p>
            <p>
              <span className="text-muted-foreground">Requested:</span>{' '}
              {formatDateTime(correction.created_at)}
            </p>
          </div>

          <FormField
            label="Review comment"
            htmlFor="result-correction-review-comment"
            error={errors.review_comment?.message}
          >
            <Textarea
              id="result-correction-review-comment"
              rows={3}
              autoFocus
              {...register('review_comment')}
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

export function ResultCorrectionsTab() {
  const { user } = useAuth()
  const [status, setStatus] = useState<CorrectionStatus>('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [reviewTarget, setReviewTarget] = useState<ResultCorrection | null>(null)

  const correctionsQuery = useQuery({
    queryKey: ['results', 'corrections', status, search, page],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/results/corrections', {
        params: {
          query: {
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
  const corrections = correctionsQuery.data?.items ?? []
  const pageCount = pageCountOf(correctionsQuery.data?.total ?? 0)

  const columns: DataTableColumn<ResultCorrection>[] = [
    {
      key: 'requested',
      header: 'Requested',
      cell: (correction) => formatDateTime(correction.created_at),
    },
    {
      key: 'result',
      header: 'Result',
      cell: (correction) => (
        <span className="font-mono text-xs">
          {correction.exam_result_id.slice(0, 8)}
        </span>
      ),
    },
    {
      key: 'marks',
      header: 'Marks',
      cell: (correction) =>
        `${correction.original_marks} → ${correction.proposed_marks}`,
    },
    {
      key: 'reason',
      header: 'Reason',
      cell: (correction) => correction.reason,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (correction) => <ResultCorrectionStatusBadge status={correction.status} />,
    },
    {
      key: 'review_comment',
      header: 'Review comment',
      cell: (correction) => correction.review_comment ?? '—',
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (correction) => {
        if (
          !user ||
          correction.status !== 'PENDING' ||
          !canReviewResultCorrection(user, correction.requested_by)
        ) {
          return null
        }
        return (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setReviewTarget(correction)}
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
        <CardTitle>Result correction requests</CardTitle>
        <CardDescription>
          Requests to change approved or published results. A different school
          administrator or head teacher must approve or reject each request.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 sm:flex-row">
          <Select
            aria-label="Filter by correction status"
            className="sm:w-48"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value as CorrectionStatus)
              setPage(1)
            }}
          >
            <option value="">All statuses</option>
            <option value="PENDING">Pending</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
          </Select>
        </div>

        <SearchForm
          value={searchInput}
          onChange={setSearchInput}
          onSubmit={() => {
            setSearch(searchInput.trim())
            setPage(1)
          }}
          placeholder="Search the reason"
          ariaLabel="Search result correction requests"
        />

        <DataTable
          columns={columns}
          rows={corrections}
          getRowId={(correction) => correction.id}
          isLoading={correctionsQuery.isLoading}
          error={
            correctionsQuery.error ? getErrorMessage(correctionsQuery.error) : null
          }
          emptyMessage={
            status || search
              ? 'No result correction requests match these filters.'
              : 'No result correction requests.'
          }
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
      </CardContent>

      {reviewTarget ? (
        <ReviewDialog
          key={reviewTarget.id}
          correction={reviewTarget}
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
