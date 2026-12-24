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
import { useAuth } from '@/features/auth/use-auth'
import { formatDateTime } from '@/lib/format'

import { CorrectionStatusBadge } from './attendance-badges'
import {
  formatAttendanceStatus,
  formatTimeValue,
  isAttendanceReviewer,
} from './attendance-rules'

type Correction = components['schemas']['AttendanceCorrectionResponse']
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
  correction: Correction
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
        '/api/v1/attendance/corrections/{correction_id}/review',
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
      void queryClient.invalidateQueries({ queryKey: ['attendance'] })
      toast.success(
        args.approve ? 'Correction request approved.' : 'Correction request rejected.',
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
          <DialogTitle>Review correction request</DialogTitle>
          <DialogDescription>
            {formatAttendanceStatus(correction.old_status)} to{' '}
            {formatAttendanceStatus(correction.proposed_status)}. Approval changes the
            attendance record. You cannot review your own request.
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
            {correction.proposed_remarks ? (
              <p>
                <span className="text-muted-foreground">New remarks:</span>{' '}
                {correction.proposed_remarks}
              </p>
            ) : null}
            {correction.proposed_arrival_time ? (
              <p>
                <span className="text-muted-foreground">New arrival time:</span>{' '}
                {formatTimeValue(correction.proposed_arrival_time)}
              </p>
            ) : null}
          </div>

          <FormField
            label="Review comment"
            htmlFor="correction-review-comment"
            error={errors.review_comment?.message}
          >
            <Textarea
              id="correction-review-comment"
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

function changeSummary(correction: Correction): string {
  const parts = [
    `${formatAttendanceStatus(correction.old_status)} → ${formatAttendanceStatus(correction.proposed_status)}`,
  ]
  if (correction.old_arrival_time !== correction.proposed_arrival_time) {
    parts.push(
      `Arrival: ${formatTimeValue(correction.old_arrival_time) || '—'} → ${formatTimeValue(correction.proposed_arrival_time) || '—'}`,
    )
  }
  if (correction.old_remarks !== correction.proposed_remarks) {
    parts.push(
      `Remarks: ${correction.old_remarks ?? '—'} → ${correction.proposed_remarks ?? '—'}`,
    )
  }
  return parts.join(' · ')
}

export function CorrectionsTab() {
  const { user } = useAuth()
  const reviewer = user ? isAttendanceReviewer(user) : false
  const canRequest = user?.permissions.includes('attendance.correct.request') ?? false

  const [status, setStatus] = useState<CorrectionStatus>('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [reviewTarget, setReviewTarget] = useState<Correction | null>(null)

  const correctionsQuery = useQuery({
    queryKey: ['attendance', 'corrections', status, search, page],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/attendance/corrections', {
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

  const columns: DataTableColumn<Correction>[] = [
    {
      key: 'requested',
      header: 'Requested',
      cell: (correction) => formatDateTime(correction.created_at),
    },
    {
      key: 'change',
      header: 'Change',
      cell: (correction) => (
        <span className="text-sm">{changeSummary(correction)}</span>
      ),
    },
    {
      key: 'reason',
      header: 'Reason',
      cell: (correction) => correction.reason,
    },
    {
      key: 'status',
      header: 'Status',
      cell: (correction) => <CorrectionStatusBadge status={correction.review_status} />,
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
          !reviewer ||
          correction.review_status !== 'PENDING' ||
          correction.requested_by === user?.id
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
        <CardTitle>Correction requests</CardTitle>
        <CardDescription>
          Requests to change submitted attendance. A different school administrator or
          head teacher must approve or reject each request.
        </CardDescription>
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
            placeholder="Search the reason or remarks"
            ariaLabel="Search correction requests"
          />
          <Select
            aria-label="Filter by review status"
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

        {!canRequest && !reviewer ? (
          <p className="text-xs text-muted-foreground">
            You can view correction requests that you sent.
          </p>
        ) : null}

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
              ? 'No correction requests match these filters.'
              : 'No correction requests.'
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
