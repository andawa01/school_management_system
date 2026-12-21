import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { ArrowLeft, LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router-dom'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { AuthCard } from '@/features/auth/auth-card'

const forgotSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, 'Enter your email address.')
    .pipe(z.email('Enter a valid email address.')),
})

type ForgotValues = z.infer<typeof forgotSchema>

export function ForgotPasswordPage() {
  const [formError, setFormError] = useState<string | null>(null)
  const [submittedEmail, setSubmittedEmail] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ForgotValues>({
    resolver: zodResolver(forgotSchema),
    defaultValues: { email: '' },
  })

  const requestMutation = useMutation({
    mutationFn: async (values: ForgotValues) => {
      const { data } = await api.POST('/api/v1/auth/password-reset/request', {
        body: { email: values.email },
      })
      return data
    },
    onSuccess: (_data, values) => {
      setFormError(null)
      setSubmittedEmail(values.email.trim().toLowerCase())
    },
    onError: (error) => {
      setFormError(getErrorMessage(error))
    },
  })

  const onSubmit = handleSubmit((values) => requestMutation.mutate(values))

  return (
    <AuthCard
      title="Forgot password"
      description="Enter your email and we will send a reset link."
      footer={
        <Link
          to="/auth/login"
          className="inline-flex items-center gap-1.5 text-primary hover:underline"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          Back to sign in
        </Link>
      }
    >
      {submittedEmail ? (
        <div className="space-y-4">
          <Alert>
            <AlertDescription>
              If an active account uses {submittedEmail}, a password reset link has been
              sent. Check your email inbox.
            </AlertDescription>
          </Alert>
          <Button
            type="button"
            variant="outline"
            className="w-full"
            onClick={() => setSubmittedEmail(null)}
          >
            Use another email
          </Button>
        </div>
      ) : (
        <form onSubmit={onSubmit} noValidate className="space-y-4">
          {formError ? (
            <Alert variant="destructive">
              <AlertDescription>{formError}</AlertDescription>
            </Alert>
          ) : null}

          <div className="space-y-2">
            <label htmlFor="forgot-email" className="text-sm font-medium">
              Email
            </label>
            <Input
              id="forgot-email"
              type="email"
              autoComplete="email"
              autoFocus
              aria-invalid={Boolean(errors.email)}
              {...register('email')}
            />
            {errors.email ? (
              <p role="alert" className="text-xs font-medium text-destructive">
                {errors.email.message}
              </p>
            ) : null}
          </div>

          <Button type="submit" className="w-full" disabled={requestMutation.isPending}>
            {requestMutation.isPending ? (
              <>
                <LoaderCircle className="animate-spin" aria-hidden="true" />
                Sending link...
              </>
            ) : (
              'Send reset link'
            )}
          </Button>
        </form>
      )}
    </AuthCard>
  )
}
