import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { ApiError, api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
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
import { Textarea } from '@/components/ui/textarea'

type SchoolSettings = components['schemas']['SchoolSettingsResponse']

const schoolSchema = z.object({
  school_name: z
    .string()
    .trim()
    .min(1, 'Enter the school name.')
    .max(200, 'Use 200 characters or fewer.'),
  school_code: z
    .string()
    .trim()
    .min(1, 'Enter the school code.')
    .max(50, 'Use 50 characters or fewer.'),
  address: z.string().trim().max(500, 'Use 500 characters or fewer.'),
  phone: z.string().trim().max(50, 'Use 50 characters or fewer.'),
  email: z
    .string()
    .trim()
    .max(255, 'Use 255 characters or fewer.')
    .refine(
      (value) => value === '' || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value),
      'Enter a valid email address.',
    ),
  currency_code: z
    .string()
    .trim()
    .refine(
      (value) => /^[A-Za-z]{3}$/.test(value),
      'Use three letters, for example KES or USD.',
    ),
  timezone: z
    .string()
    .trim()
    .min(1, 'Enter a timezone.')
    .max(64, 'Use 64 characters or fewer.')
    .refine((value) => {
      try {
        new Intl.DateTimeFormat(undefined, { timeZone: value })
        return true
      } catch {
        return false
      }
    }, 'Use a valid timezone, for example Africa/Nairobi.'),
})

type SchoolValues = z.infer<typeof schoolSchema>

function SchoolProfileEditor({
  settings,
  canManage,
}: {
  settings: SchoolSettings | null
  canManage: boolean
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SchoolValues>({
    resolver: zodResolver(schoolSchema),
    defaultValues: {
      school_name: settings?.school_name ?? '',
      school_code: settings?.school_code ?? '',
      address: settings?.address ?? '',
      phone: settings?.phone ?? '',
      email: settings?.email ?? '',
      currency_code: settings?.currency_code ?? 'KES',
      timezone: settings?.timezone ?? 'Africa/Nairobi',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: SchoolValues) => {
      const { data } = await api.PUT('/api/v1/settings/school', {
        body: {
          school_name: values.school_name,
          school_code: values.school_code,
          address: values.address === '' ? null : values.address,
          phone: values.phone === '' ? null : values.phone,
          email: values.email === '' ? null : values.email,
          currency_code: values.currency_code.toUpperCase(),
          timezone: values.timezone,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (saved) => {
      queryClient.setQueryData(['settings', 'school'], saved)
      toast.success('School profile saved.')
    },
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle>School profile</CardTitle>
        <CardDescription>
          Basic school details used across the portal, such as the school name, currency
          and timezone.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {!settings ? (
          <Alert>
            <AlertDescription>
              The school profile is not set up yet. Fill in the details and save them.
            </AlertDescription>
          </Alert>
        ) : null}
        {!canManage ? (
          <Alert>
            <AlertDescription>
              You can view the school profile. Only school administrators can change
              settings.
            </AlertDescription>
          </Alert>
        ) : null}

        <form onSubmit={handleSubmit((values) => mutation.mutate(values))} noValidate>
          <fieldset disabled={!canManage || mutation.isPending} className="space-y-4">
            {mutation.isError ? (
              <Alert variant="destructive">
                <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
              </Alert>
            ) : null}

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                label="School name"
                htmlFor="school-name"
                error={errors.school_name?.message}
                required
              >
                <Input
                  id="school-name"
                  autoFocus={canManage}
                  {...register('school_name')}
                />
              </FormField>
              <FormField
                label="School code"
                htmlFor="school-code"
                error={errors.school_code?.message}
                required
              >
                <Input id="school-code" {...register('school_code')} />
              </FormField>
            </div>

            <FormField
              label="Address"
              htmlFor="school-address"
              error={errors.address?.message}
            >
              <Textarea id="school-address" rows={3} {...register('address')} />
            </FormField>

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                label="Phone"
                htmlFor="school-phone"
                error={errors.phone?.message}
              >
                <Input id="school-phone" {...register('phone')} />
              </FormField>
              <FormField
                label="Email"
                htmlFor="school-email"
                error={errors.email?.message}
              >
                <Input id="school-email" type="email" {...register('email')} />
              </FormField>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                label="Currency code"
                htmlFor="school-currency"
                error={errors.currency_code?.message}
                hint="Three letters, for example KES or USD."
                required
              >
                <Input
                  id="school-currency"
                  maxLength={3}
                  className="uppercase"
                  {...register('currency_code')}
                />
              </FormField>
              <FormField
                label="Timezone"
                htmlFor="school-timezone"
                error={errors.timezone?.message}
                hint="For example Africa/Nairobi."
                required
              >
                <Input id="school-timezone" {...register('timezone')} />
              </FormField>
            </div>

            <div className="flex justify-end">
              <Button type="submit" disabled={!canManage || mutation.isPending}>
                {mutation.isPending ? (
                  <LoaderCircle className="animate-spin" aria-hidden="true" />
                ) : null}
                Save profile
              </Button>
            </div>
          </fieldset>
        </form>
      </CardContent>
    </Card>
  )
}

export function SchoolProfileForm({ canManage }: { canManage: boolean }) {
  const query = useQuery({
    queryKey: ['settings', 'school'],
    queryFn: async (): Promise<SchoolSettings | null> => {
      try {
        const { data } = await api.GET('/api/v1/settings/school')
        return data ?? null
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) {
          return null
        }
        throw error
      }
    },
  })

  if (query.isLoading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>School profile</CardTitle>
          <CardDescription>Loading school profile...</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-20 w-full" />
        </CardContent>
      </Card>
    )
  }

  if (query.error) {
    return (
      <Alert variant="destructive">
        <AlertDescription>{getErrorMessage(query.error)}</AlertDescription>
      </Alert>
    )
  }

  return (
    <SchoolProfileEditor
      key={query.data?.id ?? 'new'}
      settings={query.data ?? null}
      canManage={canManage}
    />
  )
}
