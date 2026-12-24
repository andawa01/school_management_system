import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle, RotateCcw, Save } from 'lucide-react'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { formatDateTime } from '@/lib/format'

type SystemSetting = components['schemas']['SystemSettingResponse']

function settingValueToString(value: unknown): string {
  if (value === null || value === undefined) {
    return ''
  }
  return String(value)
}

function validateSetting(key: string, raw: string, isInteger: boolean): string | null {
  const value = raw.trim()
  if (value === '') {
    return 'Enter a value.'
  }
  if (isInteger) {
    if (!/^\d+$/.test(value) || Number(value) < 1) {
      return 'Use a whole number of 1 or more.'
    }
    return null
  }
  if (
    key === 'admission_number_format' &&
    (!/\{year(?::[^}]*)?\}/.test(value) || !/\{sequence(?::[^}]*)?\}/.test(value))
  ) {
    return 'The format must contain {year} and {sequence}.'
  }
  return null
}

function SystemSettingRow({ setting }: { setting: SystemSetting }) {
  const queryClient = useQueryClient()
  const isInteger = typeof setting.value === 'number'
  const [value, setValue] = useState(settingValueToString(setting.value))
  const [validationError, setValidationError] = useState<string | null>(null)

  const saveMutation = useMutation({
    mutationFn: async (payload: string | number) => {
      const { data } = await api.PUT('/api/v1/settings/system/{key}', {
        params: { path: { key: setting.key } },
        body: { value: payload },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      toast.success('Setting saved.')
      void queryClient.invalidateQueries({ queryKey: ['settings', 'system'] })
    },
  })

  const resetMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.DELETE('/api/v1/settings/system/{key}', {
        params: { path: { key: setting.key } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      toast.success('Setting reset to default.')
      void queryClient.invalidateQueries({ queryKey: ['settings', 'system'] })
    },
  })

  const isPending = saveMutation.isPending || resetMutation.isPending

  function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const error = validateSetting(setting.key, value, isInteger)
    setValidationError(error)
    if (error) {
      return
    }
    saveMutation.mutate(isInteger ? Number(value.trim()) : value.trim())
  }

  return (
    <div className="rounded-lg border p-4">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <code className="text-sm font-semibold">{setting.key}</code>
            <Badge
              variant="outline"
              className={
                setting.updated_at
                  ? 'border-transparent bg-brand-blue/10 text-brand-blue'
                  : 'border-transparent bg-slate-100 text-slate-700'
              }
            >
              {setting.updated_at ? 'Custom' : 'Default'}
            </Badge>
          </div>
          <p className="text-sm text-muted-foreground">{setting.description}</p>
          {setting.updated_at ? (
            <p className="text-xs text-muted-foreground">
              Last updated {formatDateTime(setting.updated_at)}
            </p>
          ) : null}
        </div>

        <form
          onSubmit={handleSave}
          noValidate
          className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-center"
        >
          <label htmlFor={`setting-${setting.key}`} className="sr-only">
            Value for {setting.key}
          </label>
          <Input
            id={`setting-${setting.key}`}
            type={isInteger ? 'number' : 'text'}
            min={isInteger ? 1 : undefined}
            step={isInteger ? 1 : undefined}
            value={value}
            onChange={(event) => {
              setValue(event.target.value)
              setValidationError(null)
              saveMutation.reset()
            }}
            aria-invalid={Boolean(validationError || saveMutation.isError)}
            className="sm:w-64"
          />
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={isPending}>
              {saveMutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : (
                <Save aria-hidden="true" />
              )}
              Save
            </Button>
            {setting.updated_at ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => resetMutation.mutate()}
                disabled={isPending}
              >
                {resetMutation.isPending ? (
                  <LoaderCircle className="animate-spin" aria-hidden="true" />
                ) : (
                  <RotateCcw aria-hidden="true" />
                )}
                Reset
              </Button>
            ) : null}
          </div>
        </form>
      </div>

      {validationError ? (
        <p role="alert" className="mt-2 text-xs font-medium text-destructive">
          {validationError}
        </p>
      ) : null}
      {saveMutation.isError ? (
        <p role="alert" className="mt-2 text-xs font-medium text-destructive">
          {getErrorMessage(saveMutation.error)}
        </p>
      ) : null}
      {resetMutation.isError ? (
        <p role="alert" className="mt-2 text-xs font-medium text-destructive">
          {getErrorMessage(resetMutation.error)}
        </p>
      ) : null}
    </div>
  )
}

export function SystemSettings() {
  const query = useQuery({
    queryKey: ['settings', 'system'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/settings/system')
      return data ?? []
    },
  })
  const settings = query.data ?? []

  return (
    <Card>
      <CardHeader>
        <CardTitle>System settings</CardTitle>
        <CardDescription>
          Configure admission numbering and record retention. Reset a custom value to
          use the default again.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {query.isLoading ? (
          <>
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
          </>
        ) : query.error ? (
          <Alert variant="destructive">
            <AlertDescription>{getErrorMessage(query.error)}</AlertDescription>
          </Alert>
        ) : settings.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No system settings are defined.
          </p>
        ) : (
          settings.map((setting) => (
            <SystemSettingRow
              key={`${setting.key}:${String(setting.value)}:${setting.updated_at ?? 'default'}`}
              setting={setting}
            />
          ))
        )}
      </CardContent>
    </Card>
  )
}
