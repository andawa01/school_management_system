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
import { Select } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'

import {
  ATTENDANCE_STATUSES,
  formatAttendanceStatus,
  formatTimeValue,
  toTimeValue,
} from './attendance-rules'

type AttendanceRecord = components['schemas']['AttendanceRecordResponse']

const correctionSchema = z.object({
  proposed_status: z.enum(['PRESENT', 'ABSENT', 'LATE', 'EXCUSED', 'HALF_DAY']),
  proposed_arrival_time: z.string(),
  proposed_remarks: z.string().trim().max(500, 'Use 500 characters or fewer.'),
  reason: z
    .string()
    .trim()
    .min(1, 'Enter the reason for the correction.')
    .max(1000, 'Use 1000 characters or fewer.'),
})

type CorrectionValues = z.infer<typeof correctionSchema>

export function CorrectionRequestDialog({
  record,
  studentName,
  open,
  onOpenChange,
}: {
  record: AttendanceRecord
  studentName?: string
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CorrectionValues>({
    resolver: zodResolver(correctionSchema),
    defaultValues: {
      proposed_status: record.status as CorrectionValues['proposed_status'],
      proposed_arrival_time: formatTimeValue(record.arrival_time),
      proposed_remarks: record.remarks ?? '',
      reason: '',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: CorrectionValues) => {
      const { data } = await api.POST('/api/v1/attendance/corrections', {
        body: {
          attendance_record_id: record.id,
          proposed_status: values.proposed_status,
          proposed_arrival_time: values.proposed_arrival_time
            ? toTimeValue(values.proposed_arrival_time)
            : null,
          proposed_remarks: values.proposed_remarks || null,
          reason: values.reason,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['attendance'] })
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
          <DialogTitle>Request a correction</DialogTitle>
          <DialogDescription>
            {studentName ? `${studentName}. ` : ''}The current record is{' '}
            {formatAttendanceStatus(record.status)}
            {record.arrival_time
              ? `, arrived ${formatTimeValue(record.arrival_time)}`
              : ''}
            . A school administrator or head teacher must review the request.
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

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="New status"
              htmlFor="correction-status"
              error={errors.proposed_status?.message}
              required
            >
              <Select id="correction-status" autoFocus {...register('proposed_status')}>
                {ATTENDANCE_STATUSES.map((status) => (
                  <option key={status} value={status}>
                    {formatAttendanceStatus(status)}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField
              label="New arrival time"
              htmlFor="correction-time"
              error={errors.proposed_arrival_time?.message}
              hint="Optional."
            >
              <Input
                id="correction-time"
                type="time"
                {...register('proposed_arrival_time')}
              />
            </FormField>
          </div>

          <FormField
            label="New remarks"
            htmlFor="correction-remarks"
            error={errors.proposed_remarks?.message}
          >
            <Textarea
              id="correction-remarks"
              rows={2}
              {...register('proposed_remarks')}
            />
          </FormField>

          <FormField
            label="Reason"
            htmlFor="correction-reason"
            error={errors.reason?.message}
            required
          >
            <Textarea id="correction-reason" rows={2} {...register('reason')} />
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
