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
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { useAllTerms } from '@/features/assessments/assessment-lookups'
import { formatEnumLabel } from '@/lib/format'

import {
  ACADEMIC_EVENT_TYPE_VALUES,
  AUDIENCE_VALUES,
  fromDateTimeLocal,
  toDateTimeLocal,
  type AcademicEventType,
  type AudienceType,
} from './communication-rules'

type AcademicEvent = components['schemas']['AcademicEventResponse']

const eventSchema = z
  .object({
    academic_term_id: z.string(),
    title: z
      .string()
      .trim()
      .min(1, 'Enter a title.')
      .max(200, 'Use 200 characters or fewer.'),
    description: z.string().trim().max(5000, 'Use 5000 characters or fewer.'),
    event_type: z.enum(ACADEMIC_EVENT_TYPE_VALUES),
    start_at: z.string().min(1, 'Choose a start time.'),
    end_at: z.string().min(1, 'Choose an end time.'),
    is_all_day: z.boolean(),
    location: z.string().trim().max(255, 'Use 255 characters or fewer.'),
    audience: z.enum(AUDIENCE_VALUES),
  })
  .superRefine((values, ctx) => {
    if (values.start_at && values.end_at) {
      const start = new Date(values.start_at)
      const end = new Date(values.end_at)
      if (end < start) {
        ctx.addIssue({
          code: 'custom',
          path: ['end_at'],
          message: 'The end time must not be before the start time.',
        })
      }
    }
  })

type EventValues = z.infer<typeof eventSchema>

export function AcademicEventFormDialog({
  event,
  open,
  onOpenChange,
}: {
  event?: AcademicEvent
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isEdit = Boolean(event)
  const { years, terms, isLoading: termsLoading, error: termsError } = useAllTerms()

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<EventValues>({
    resolver: zodResolver(eventSchema),
    defaultValues: event
      ? {
          academic_term_id: event.academic_term_id ?? '',
          title: event.title,
          description: event.description ?? '',
          event_type: event.event_type as AcademicEventType,
          start_at: toDateTimeLocal(event.start_at),
          end_at: toDateTimeLocal(event.end_at),
          is_all_day: event.is_all_day,
          location: event.location ?? '',
          audience: event.audience as AudienceType,
        }
      : {
          academic_term_id: '',
          title: '',
          description: '',
          event_type: 'ACTIVITY',
          start_at: '',
          end_at: '',
          is_all_day: false,
          location: '',
          audience: 'ALL_STAFF',
        },
  })

  const mutation = useMutation({
    mutationFn: async (values: EventValues) => {
      const body = {
        academic_term_id: values.academic_term_id || null,
        title: values.title,
        description: values.description === '' ? null : values.description,
        event_type: values.event_type,
        start_at: fromDateTimeLocal(values.start_at) ?? values.start_at,
        end_at: fromDateTimeLocal(values.end_at) ?? values.end_at,
        is_all_day: values.is_all_day,
        location: values.location === '' ? null : values.location,
        audience: values.audience,
      }
      if (event) {
        const { data } = await api.PATCH('/api/v1/academic-events/{event_id}', {
          params: { path: { event_id: event.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/academic-events', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['communications'] })
      toast.success(isEdit ? 'Academic event updated.' : 'Academic event created.')
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>
            {isEdit ? 'Edit academic event' : 'New academic event'}
          </DialogTitle>
          <DialogDescription>
            Add a one-time event to the academic calendar. Draft events stay private
            until published.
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
            label="Title"
            htmlFor="event-title"
            error={errors.title?.message}
            required
          >
            <Input id="event-title" autoFocus {...register('title')} />
          </FormField>

          <FormField
            label="Description"
            htmlFor="event-description"
            error={errors.description?.message}
          >
            <Textarea id="event-description" rows={3} {...register('description')} />
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Event type"
              htmlFor="event-type"
              error={errors.event_type?.message}
              required
            >
              <Select id="event-type" {...register('event_type')}>
                {ACADEMIC_EVENT_TYPE_VALUES.map((value) => (
                  <option key={value} value={value}>
                    {formatEnumLabel(value)}
                  </option>
                ))}
              </Select>
            </FormField>

            <FormField
              label="Audience"
              htmlFor="event-audience"
              error={errors.audience?.message}
              required
            >
              <Select id="event-audience" {...register('audience')}>
                {AUDIENCE_VALUES.map((value) => (
                  <option key={value} value={value}>
                    {formatEnumLabel(value)}
                  </option>
                ))}
              </Select>
            </FormField>
          </div>

          <FormField
            label="Academic term"
            htmlFor="event-term"
            error={errors.academic_term_id?.message}
            hint={
              termsError
                ? getErrorMessage(termsError)
                : 'Optional. Link the event to an academic term.'
            }
          >
            <Select
              id="event-term"
              disabled={termsLoading}
              {...register('academic_term_id')}
            >
              <option value="">Not linked to a term</option>
              {terms.map((term) => {
                const year = years.find((row) => row.id === term.academic_year_id)
                return (
                  <option key={term.id} value={term.id}>
                    {year ? `${year.name} · ` : ''}Term {term.term_number} · {term.name}
                  </option>
                )
              })}
            </Select>
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Starts"
              htmlFor="event-start"
              error={errors.start_at?.message}
              required
            >
              <Input id="event-start" type="datetime-local" {...register('start_at')} />
            </FormField>

            <FormField
              label="Ends"
              htmlFor="event-end"
              error={errors.end_at?.message}
              required
            >
              <Input id="event-end" type="datetime-local" {...register('end_at')} />
            </FormField>
          </div>

          <div className="flex items-start gap-2.5 rounded-md border p-3">
            <input
              id="event-all-day"
              type="checkbox"
              className="mt-0.5 size-4 rounded border-input accent-primary"
              {...register('is_all_day')}
            />
            <div className="space-y-0.5">
              <Label htmlFor="event-all-day" className="cursor-pointer">
                All day
              </Label>
              <p className="text-xs text-muted-foreground">
                Mark the event as an all-day event.
              </p>
            </div>
          </div>

          <FormField
            label="Location"
            htmlFor="event-location"
            error={errors.location?.message}
          >
            <Input id="event-location" {...register('location')} />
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
              {isEdit ? 'Save changes' : 'Create event'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
