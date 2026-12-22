import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Textarea } from '@/components/ui/textarea'

type Assessment = components['schemas']['AssessmentResponse']

const reviewSchema = z.object({
  review_comment: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
})

type ReviewValues = z.infer<typeof reviewSchema>

export function AssessmentReviewDialog({
  assessment,
  open,
  onOpenChange,
}: {
  assessment: Assessment
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const [formError, setFormError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ReviewValues>({
    resolver: zodResolver(reviewSchema),
    defaultValues: { review_comment: '' },
  })

  const mutation = useMutation({
    mutationFn: async (args: {
      decision: 'APPROVE' | 'RETURN'
      review_comment: string | null
    }) => {
      const { data } = await api.POST('/api/v1/assessments/{assessment_id}/review', {
        params: { path: { assessment_id: assessment.id } },
        body: args,
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (_, args) => {
      void queryClient.invalidateQueries({ queryKey: ['assessments'] })
      void queryClient.invalidateQueries({ queryKey: ['results'] })
      toast.success(
        args.decision === 'APPROVE'
          ? 'Results approved.'
          : 'Results returned for correction.',
      )
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const submit = (decision: 'APPROVE' | 'RETURN') =>
    handleSubmit((values) => {
      const comment = values.review_comment.trim()
      if (decision === 'RETURN' && comment === '') {
        setFormError('Enter a comment to return the results for correction.')
        return
      }
      setFormError(null)
      mutation.mutate({ decision, review_comment: comment || null })
    })()

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Review results</DialogTitle>
          <DialogDescription>
            Approve or return the results for {assessment.title}. You cannot review
            results that you submitted. Returning the results needs a comment.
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

          {formError ? (
            <Alert variant="destructive">
              <AlertDescription>{formError}</AlertDescription>
            </Alert>
          ) : null}

          <FormField
            label="Review comment"
            htmlFor="assessment-review-comment"
            error={errors.review_comment?.message}
            hint="Required to return the results for correction."
          >
            <Textarea
              id="assessment-review-comment"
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
              onClick={() => void submit('RETURN')}
              disabled={mutation.isPending}
            >
              Return for correction
            </Button>
            <Button
              type="button"
              onClick={() => void submit('APPROVE')}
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
