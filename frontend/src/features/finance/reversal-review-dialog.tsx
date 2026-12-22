import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { formatAdjustmentRequestType } from './finance-rules'

type AdjustmentRequest = components['schemas']['PaymentAdjustmentRequestResponse']

export function ReversalReviewDialog({
  request,
  open,
  onOpenChange,
}: {
  request: AdjustmentRequest
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const [comment, setComment] = useState('')

  const mutation = useMutation({
    mutationFn: async (approve: boolean) => {
      const { data } = await api.POST(
        '/api/v1/payment-adjustment-requests/{request_id}/review',
        {
          params: { path: { request_id: request.id } },
          body: { approve, review_comment: comment || undefined },
        },
      )
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return { approve }
    },
    onSuccess: ({ approve }) => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success(approve ? 'Request approved.' : 'Request rejected.')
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
            Review {formatAdjustmentRequestType(request.request_type)}
          </DialogTitle>
          <DialogDescription>Reason: {request.reason}</DialogDescription>
        </DialogHeader>

        <div className="space-y-2">
          <Label htmlFor="review-comment">Review comment</Label>
          <Textarea
            id="review-comment"
            value={comment}
            onChange={(event) => setComment(event.target.value)}
            rows={3}
            placeholder="Optional review note."
          />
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
          <Button
            type="button"
            variant="outline"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate(false)}
          >
            {mutation.isPending ? (
              <LoaderCircle className="animate-spin" aria-hidden="true" />
            ) : null}
            Reject
          </Button>
          <Button
            type="button"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate(true)}
          >
            Approve
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
