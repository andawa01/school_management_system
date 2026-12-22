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
import { useCurrency } from './finance-lookups'
import { formatMoney } from './finance-rules'

type Refund = components['schemas']['RefundResponse']

export function RefundReviewDialog({
  refund,
  open,
  onOpenChange,
}: {
  refund: Refund
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const currency = useCurrency()

  const mutation = useMutation({
    mutationFn: async (approve: boolean) => {
      const { data } = await api.POST('/api/v1/refunds/{refund_id}/review', {
        params: { path: { refund_id: refund.id } },
        body: { approve },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return { data, approve }
    },
    onSuccess: ({ approve }) => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success(approve ? 'Refund approved.' : 'Refund rejected.')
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
          <DialogTitle>Review refund {refund.refund_reference}</DialogTitle>
          <DialogDescription>
            Amount {formatMoney(refund.amount, currency)}. Reason: {refund.reason}
          </DialogDescription>
        </DialogHeader>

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
