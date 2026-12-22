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
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'

type ExamResult = components['schemas']['ExamResultResponse']

export function ResultCorrectionDialog({
  result,
  maximumMarks,
  open,
  onOpenChange,
}: {
  result: ExamResult
  maximumMarks: number
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const studentName = `${result.first_name} ${result.last_name}`

  const correctionSchema = z.object({
    proposed_marks: z
      .string()
      .trim()
      .min(1, 'Enter the new marks.')
      .regex(/^\d+$/, 'Use a whole number.')
      .refine(
        (value) => Number(value) <= maximumMarks,
        `Marks must be between 0 and ${maximumMarks}.`,
      )
      .refine(
        (value) => Number(value) !== result.marks_obtained,
        'The correction must change the marks.',
      ),
    reason: z
      .string()
      .trim()
      .min(1, 'Enter the reason for the correction.')
      .max(1000, 'Use 1000 characters or fewer.'),
  })

  type CorrectionValues = z.infer<typeof correctionSchema>

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CorrectionValues>({
    resolver: zodResolver(correctionSchema),
    defaultValues: { proposed_marks: '', reason: '' },
  })

  const mutation = useMutation({
    mutationFn: async (values: CorrectionValues) => {
      const { data } = await api.POST('/api/v1/results/corrections', {
        body: {
          exam_result_id: result.id,
          proposed_marks: Number(values.proposed_marks),
          reason: values.reason,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['assessments'] })
      void queryClient.invalidateQueries({ queryKey: ['results'] })
      toast.success('Correction request sent.')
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
          <DialogTitle>Request a result correction</DialogTitle>
          <DialogDescription>
            {studentName} has {result.marks_obtained} marks out of {maximumMarks}. A
            school administrator or head teacher must review the request.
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
            label="New marks"
            htmlFor="correction-marks"
            error={errors.proposed_marks?.message}
            hint={`Current marks: ${result.marks_obtained}.`}
            required
          >
            <Input
              id="correction-marks"
              type="number"
              min={0}
              max={maximumMarks}
              step={1}
              inputMode="numeric"
              autoFocus
              {...register('proposed_marks')}
            />
          </FormField>

          <FormField
            label="Reason"
            htmlFor="correction-reason"
            error={errors.reason?.message}
            required
          >
            <Textarea id="correction-reason" rows={3} {...register('reason')} />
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
              Send request
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
