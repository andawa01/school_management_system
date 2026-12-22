import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Label } from '@/components/ui/label'

import { useNotificationPreferences } from './communication-lookups'
import {
  CHANNEL_LABELS,
  DEFAULT_PREFERENCES,
  NOTIFICATION_CHANNEL_VALUES,
  type NotificationChannel,
} from './communication-rules'

const CHANNEL_HINTS: Record<NotificationChannel, string> = {
  IN_APP: 'Show notifications inside the school system.',
  SMS: 'Send text messages to your registered phone number.',
  EMAIL: 'Send email to your registered email address.',
}

function applyPreferences(
  rows: { channel: string; is_enabled: boolean }[],
): Record<NotificationChannel, boolean> {
  const next = { ...DEFAULT_PREFERENCES }
  for (const pref of rows) {
    if (pref.channel in next) {
      next[pref.channel as NotificationChannel] = pref.is_enabled
    }
  }
  return next
}

export function NotificationPreferencesPanel() {
  const preferencesQuery = useNotificationPreferences()

  if (preferencesQuery.isLoading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Notification preferences</CardTitle>
          <CardDescription>Loading notification preferences...</CardDescription>
        </CardHeader>
      </Card>
    )
  }

  if (preferencesQuery.error) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Notification preferences</CardTitle>
          <CardDescription>
            <span role="alert" className="text-destructive">
              {getErrorMessage(preferencesQuery.error)}
            </span>
          </CardDescription>
        </CardHeader>
      </Card>
    )
  }

  return (
    <NotificationPreferencesForm
      key={preferencesQuery.dataUpdatedAt}
      initialValues={applyPreferences(preferencesQuery.data ?? [])}
    />
  )
}

function NotificationPreferencesForm({
  initialValues,
}: {
  initialValues: Record<NotificationChannel, boolean>
}) {
  const queryClient = useQueryClient()
  const [values, setValues] = useState(initialValues)

  const mutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.PUT('/api/v1/notifications/preferences', {
        body: {
          preferences: NOTIFICATION_CHANNEL_VALUES.map((channel) => ({
            channel,
            is_enabled: values[channel],
          })),
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (rows) => {
      setValues(applyPreferences(rows))
      void queryClient.invalidateQueries({
        queryKey: ['communications', 'notification-preferences'],
      })
      toast.success('Notification preferences saved.')
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle>Notification preferences</CardTitle>
        <CardDescription>
          Choose how the school contacts you. In-app notifications appear in this system
          when enabled.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-3">
          {NOTIFICATION_CHANNEL_VALUES.map((channel) => (
            <div
              key={channel}
              className="flex items-start gap-2.5 rounded-md border p-3"
            >
              <input
                id={`notification-pref-${channel}`}
                type="checkbox"
                className="mt-0.5 size-4 rounded border-input accent-primary"
                checked={values[channel]}
                disabled={mutation.isPending}
                onChange={(event) =>
                  setValues((current) => ({
                    ...current,
                    [channel]: event.target.checked,
                  }))
                }
              />
              <div className="space-y-0.5">
                <Label
                  htmlFor={`notification-pref-${channel}`}
                  className="cursor-pointer"
                >
                  {CHANNEL_LABELS[channel]}
                </Label>
                <p className="text-xs text-muted-foreground">
                  {CHANNEL_HINTS[channel]}
                </p>
              </div>
            </div>
          ))}
        </div>

        <Button
          type="button"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending}
        >
          {mutation.isPending ? (
            <LoaderCircle className="animate-spin" aria-hidden="true" />
          ) : null}
          Save preferences
        </Button>
      </CardContent>
    </Card>
  )
}
