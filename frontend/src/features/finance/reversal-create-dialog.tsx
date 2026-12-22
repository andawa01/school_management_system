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
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useCurrency, usePayment } from './finance-lookups'
import { formatMoney } from './finance-rules'

type AdjustmentRequest = components['schemas']['PaymentAdjustmentRequestResponse']

export function ReversalCreateDialog({
  request,
  open,
  onOpenChange,
}: {
  request: AdjustmentRequest
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const currency = useCurrency()
  const paymentQuery = usePayment(request.payment_id)
  const payment = paymentQuery.data
  const [amount, setAmount] = useState('')

  const mutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.POST(
        '/api/v1/payment-adjustment-requests/{request_id}/reversal',
        {
          params: { path: { request_id: request.id } },
          body: { amount: Number(amount) },
        },
      )
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['finance'] })
      toast.success('Reversal created.')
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
          <DialogTitle>Create reversal</DialogTitle>
          <DialogDescription>
            {payment
              ? `Payment ${payment.payment_reference} · ${formatMoney(payment.amount, currency)}`
              : 'Loading payment...'}
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-2">
          <Label htmlFor="reversal-amount">Amount</Label>
          <Input
            id="reversal-amount"
            type="number"
            min="0.01"
            step="0.01"
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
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
            disabled={mutation.isPending || !amount}
            onClick={() => mutation.mutate()}
          >
            {mutation.isPending ? (
              <LoaderCircle className="animate-spin" aria-hidden="true" />
            ) : null}
            Create reversal
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
