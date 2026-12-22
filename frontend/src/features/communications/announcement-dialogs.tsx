import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { Controller, useForm } from 'react-hook-form'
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
import { Textarea } from '@/components/ui/textarea'
import { formatEnumLabel } from '@/lib/format'

import {
  AUDIENCE_VALUES,
  fromDateTimeLocal,
  toDateTimeLocal,
} from './communication-rules'

type Announcement = components['schemas']['AnnouncementResponse']

const announcementSchema = z
  .object({
    title: z
      .string()
      .trim()
      .min(1, 'Enter a title.')
      .max(200, 'Use 200 characters or fewer.'),
    message: z
      .string()
      .trim()
      .min(1, 'Enter a message.')
      .max(10000, 'Use 10000 characters or fewer.'),
    audience_types: z
      .array(z.enum(AUDIENCE_VALUES))
      .min(1, 'Choose at least one audience.'),
    publish_at: z.string(),
    expires_at: z.string(),
  })
  .superRefine((values, ctx) => {
    if (values.publish_at && values.expires_at) {
      const publish = new Date(values.publish_at)
      const expires = new Date(values.expires_at)
      if (expires <= publish) {
        ctx.addIssue({
          code: 'custom',
          path: ['expires_at'],
          message: 'Expiry must be after the publish time.',
        })
      }
    }
  })

type AnnouncementValues = z.infer<typeof announcementSchema>

export function AnnouncementFormDialog({
  announcement,
  open,
  onOpenChange,
}: {
  announcement?: Announcement
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isEdit = Boolean(announcement)

  const {
    register,
    control,
    handleSubmit,
    formState: { errors },
  } = useForm<AnnouncementValues>({
    resolver: zodResolver(announcementSchema),
    defaultValues: announcement
      ? {
          title: announcement.title,
          message: announcement.message,
          audience_types: announcement.audience_types.filter((value) =>
            (AUDIENCE_VALUES as readonly string[]).includes(value),
          ) as AnnouncementValues['audience_types'],
          publish_at: toDateTimeLocal(announcement.publish_at),
          expires_at: toDateTimeLocal(announcement.expires_at),
        }
      : {
          title: '',
          message: '',
          audience_types: ['ALL_STAFF'],
          publish_at: '',
          expires_at: '',
        },
  })

  const mutation = useMutation({
    mutationFn: async (values: AnnouncementValues) => {
      const body = {
        title: values.title,
        message: values.message,
        audience_types: values.audience_types,
        publish_at: fromDateTimeLocal(values.publish_at),
        expires_at: fromDateTimeLocal(values.expires_at),
      }
      if (announcement) {
        const { data } = await api.PATCH('/api/v1/announcements/{announcement_id}', {
          params: { path: { announcement_id: announcement.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/announcements', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['communications'] })
      toast.success(isEdit ? 'Announcement updated.' : 'Announcement created.')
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
          <DialogTitle>{isEdit ? 'Edit announcement' : 'New announcement'}</DialogTitle>
          <DialogDescription>
            Announcements start as drafts. Publish a draft to make it visible to the
            selected audience.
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
            htmlFor="announcement-title"
            error={errors.title?.message}
            required
          >
            <Input id="announcement-title" autoFocus {...register('title')} />
          </FormField>

          <FormField
            label="Message"
            htmlFor="announcement-message"
            error={errors.message?.message}
            required
          >
            <Textarea id="announcement-message" rows={5} {...register('message')} />
          </FormField>

          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">
              Audience
              <span className="text-destructive" aria-hidden="true">
                *
              </span>
            </legend>
            <Controller
              control={control}
              name="audience_types"
              render={({ field }) => (
                <div className="space-y-2">
                  {AUDIENCE_VALUES.map((audience) => {
                    const checked = field.value.includes(audience)
                    return (
                      <div
                        key={audience}
                        className="flex items-start gap-2.5 rounded-md border p-3"
                      >
                        <input
                          id={`announcement-audience-${audience}`}
                          type="checkbox"
                          className="mt-0.5 size-4 rounded border-input accent-primary"
                          checked={checked}
                          onChange={(event) => {
                            const next = event.target.checked
                              ? [...field.value, audience]
                              : field.value.filter((value) => value !== audience)
                            field.onChange(next)
                          }}
                        />
                        <Label
                          htmlFor={`announcement-audience-${audience}`}
                          className="cursor-pointer"
                        >
                          {formatEnumLabel(audience)}
                        </Label>
                      </div>
                    )
                  })}
                </div>
              )}
            />
            {errors.audience_types?.message ? (
              <p role="alert" className="text-xs font-medium text-destructive">
                {errors.audience_types.message}
              </p>
            ) : null}
          </fieldset>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Publish at"
              htmlFor="announcement-publish-at"
              error={errors.publish_at?.message}
              hint="Optional. Staff see the announcement from this time."
            >
              <Input
                id="announcement-publish-at"
                type="datetime-local"
                {...register('publish_at')}
              />
            </FormField>

            <FormField
              label="Expires at"
              htmlFor="announcement-expires-at"
              error={errors.expires_at?.message}
              hint="Optional. Leave blank to keep it visible."
            >
              <Input
                id="announcement-expires-at"
                type="datetime-local"
                {...register('expires_at')}
              />
            </FormField>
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
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : null}
              {isEdit ? 'Save changes' : 'Create announcement'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
