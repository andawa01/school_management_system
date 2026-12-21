import { useEffect, useRef, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { ArrowLeft, Check, Copy, LoaderCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { Navigate, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { AuthCard } from '@/features/auth/auth-card'
import type { MfaChallenge } from '@/features/auth/challenge-store'
import { useAuth } from '@/features/auth/use-auth'

const codeSchema = z.object({
  code: z
    .string()
    .trim()
    .min(6, 'Enter the 6-digit code or a recovery code.')
    .max(20, 'Use 20 characters or fewer.'),
})

type CodeValues = z.infer<typeof codeSchema>

async function copyText(value: string, label: string) {
  try {
    await navigator.clipboard.writeText(value)
    toast.success(`${label} copied.`)
  } catch {
    toast.error(`Could not copy the ${label.toLowerCase()}. Copy it by hand.`)
  }
}

function CopyButton({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false)

  async function handleCopy() {
    await copyText(value, label)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 2000)
  }

  return (
    <Button type="button" variant="outline" size="sm" onClick={handleCopy}>
      {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
      Copy
    </Button>
  )
}

function VerifyMfaForm({ challenge }: { challenge: MfaChallenge }) {
  const { setUser, clearChallenge } = useAuth()
  const navigate = useNavigate()
  const [formError, setFormError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CodeValues>({
    resolver: zodResolver(codeSchema),
    defaultValues: { code: '' },
  })

  const verifyMutation = useMutation({
    mutationFn: async (values: CodeValues) => {
      const { data } = await api.POST('/api/v1/auth/mfa/verify', {
        body: { challenge_token: challenge.token, code: values.code },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (data) => {
      if (data.status === 'authenticated' && data.user) {
        setUser(data.user)
        clearChallenge()
        toast.success('Signed in successfully.')
        navigate(challenge.redirectTo ?? '/app/dashboard', { replace: true })
      } else {
        setFormError('The server returned an unexpected verification result.')
      }
    },
    onError: (error) => {
      setFormError(getErrorMessage(error))
    },
  })

  function handleUseAnotherAccount() {
    clearChallenge()
    navigate('/auth/login', { replace: true })
  }

  return (
    <AuthCard
      title="Two-step verification"
      description={
        challenge.email
          ? `Enter the code from your authenticator app for ${challenge.email}.`
          : 'Enter the code from your authenticator app.'
      }
      footer={
        <button
          type="button"
          onClick={handleUseAnotherAccount}
          className="inline-flex items-center gap-1.5 text-primary hover:underline"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          Use another account
        </button>
      }
    >
      <form
        onSubmit={handleSubmit((values) => verifyMutation.mutate(values))}
        noValidate
        className="space-y-4"
      >
        {formError ? (
          <Alert variant="destructive">
            <AlertDescription>{formError}</AlertDescription>
          </Alert>
        ) : null}

        <div className="space-y-2">
          <label htmlFor="mfa-code" className="text-sm font-medium">
            Verification code
          </label>
          <Input
            id="mfa-code"
            inputMode="text"
            autoComplete="one-time-code"
            autoFocus
            placeholder="6-digit code or recovery code"
            aria-invalid={Boolean(errors.code)}
            {...register('code')}
          />
          {errors.code ? (
            <p role="alert" className="text-xs font-medium text-destructive">
              {errors.code.message}
            </p>
          ) : (
            <p className="text-xs text-muted-foreground">
              You can also enter one of your recovery codes.
            </p>
          )}
        </div>

        <Button type="submit" className="w-full" disabled={verifyMutation.isPending}>
          {verifyMutation.isPending ? (
            <>
              <LoaderCircle className="animate-spin" aria-hidden="true" />
              Verifying...
            </>
          ) : (
            'Verify and sign in'
          )}
        </Button>
      </form>
    </AuthCard>
  )
}

function EnrollMfaForm({ challenge }: { challenge: MfaChallenge }) {
  const { clearChallenge, refreshUser } = useAuth()
  const navigate = useNavigate()
  const [formError, setFormError] = useState<string | null>(null)
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null)
  const [continuing, setContinuing] = useState(false)
  const startedRef = useRef(false)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CodeValues>({
    resolver: zodResolver(codeSchema),
    defaultValues: { code: '' },
  })

  const startMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.POST('/api/v1/auth/mfa/totp/start', {
        body: { challenge_token: challenge.token },
      })
      if (!data) {
        throw new Error('Could not start authenticator setup.')
      }
      return data
    },
    onError: (error) => {
      setFormError(getErrorMessage(error))
    },
  })

  const { mutate: startTotp } = startMutation

  useEffect(() => {
    if (startedRef.current) {
      return
    }
    startedRef.current = true
    startTotp()
  }, [startTotp])

  const confirmMutation = useMutation({
    mutationFn: async (values: CodeValues) => {
      const { data } = await api.POST('/api/v1/auth/mfa/totp/confirm', {
        body: { code: values.code, challenge_token: challenge.token },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (data) => {
      setFormError(null)
      setRecoveryCodes(data.recovery_codes)
    },
    onError: (error) => {
      setFormError(getErrorMessage(error))
    },
  })

  async function handleContinue() {
    setContinuing(true)
    try {
      await refreshUser()
      clearChallenge()
      toast.success('Two-step verification enabled.')
      navigate(challenge.redirectTo ?? '/app/dashboard', { replace: true })
    } catch (error) {
      setFormError(getErrorMessage(error))
    } finally {
      setContinuing(false)
    }
  }

  function handleBackToSignIn() {
    clearChallenge()
    navigate('/auth/login', { replace: true })
  }

  if (recoveryCodes) {
    return (
      <AuthCard
        title="Save your recovery codes"
        description="Use one of these codes if you cannot access your authenticator app. Each code works once."
      >
        <div className="space-y-4">
          {formError ? (
            <Alert variant="destructive">
              <AlertDescription>{formError}</AlertDescription>
            </Alert>
          ) : null}

          <Alert>
            <AlertDescription>
              Store these codes in a safe place. You will not see them again.
            </AlertDescription>
          </Alert>

          <ul className="grid grid-cols-2 gap-2 rounded-md border bg-muted/40 p-4 font-mono text-sm">
            {recoveryCodes.map((code) => (
              <li key={code}>{code}</li>
            ))}
          </ul>

          <CopyButton value={recoveryCodes.join('\n')} label="Recovery codes" />

          <Button
            type="button"
            className="w-full"
            onClick={handleContinue}
            disabled={continuing}
          >
            {continuing ? (
              <>
                <LoaderCircle className="animate-spin" aria-hidden="true" />
                Opening dashboard...
              </>
            ) : (
              'Continue to dashboard'
            )}
          </Button>
        </div>
      </AuthCard>
    )
  }

  return (
    <AuthCard
      title="Set up two-step verification"
      description="Your role requires two-step verification. Add this account to an authenticator app."
      footer={
        <button
          type="button"
          onClick={handleBackToSignIn}
          className="inline-flex items-center gap-1.5 text-primary hover:underline"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          Use another account
        </button>
      }
    >
      {startMutation.isPending ? (
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
          Preparing authenticator setup...
        </div>
      ) : startMutation.isError ? (
        <div className="space-y-4">
          <Alert variant="destructive">
            <AlertDescription>
              {formError ?? 'Could not start authenticator setup.'}
            </AlertDescription>
          </Alert>
          <Button
            type="button"
            variant="outline"
            className="w-full"
            onClick={() => {
              setFormError(null)
              startTotp()
            }}
          >
            Try again
          </Button>
        </div>
      ) : startMutation.data ? (
        <div className="space-y-5">
          <ol className="list-decimal space-y-2 pl-5 text-sm text-muted-foreground">
            <li>Open your authenticator app and add a new account.</li>
            <li>Enter the setup key below, or use the setup URI.</li>
            <li>Enter the 6-digit code from the app to finish.</li>
          </ol>

          <div className="space-y-2">
            <p className="text-sm font-medium">Setup key</p>
            <div className="flex items-center gap-2">
              <code className="min-w-0 flex-1 rounded-md border bg-muted/40 px-3 py-2 font-mono text-sm break-all">
                {startMutation.data.secret}
              </code>
              <CopyButton value={startMutation.data.secret} label="Setup key" />
            </div>
          </div>

          <details className="text-sm">
            <summary className="cursor-pointer text-muted-foreground hover:text-foreground">
              Use the setup URI
            </summary>
            <div className="mt-2 flex items-start gap-2">
              <code className="min-w-0 flex-1 rounded-md border bg-muted/40 px-3 py-2 font-mono text-xs break-all">
                {startMutation.data.otpauth_uri}
              </code>
              <CopyButton value={startMutation.data.otpauth_uri} label="Setup URI" />
            </div>
          </details>

          <form
            onSubmit={handleSubmit((values) => confirmMutation.mutate(values))}
            noValidate
            className="space-y-4"
          >
            {formError ? (
              <Alert variant="destructive">
                <AlertDescription>{formError}</AlertDescription>
              </Alert>
            ) : null}

            <div className="space-y-2">
              <label htmlFor="enroll-code" className="text-sm font-medium">
                Verification code
              </label>
              <Input
                id="enroll-code"
                inputMode="numeric"
                autoComplete="one-time-code"
                autoFocus
                placeholder="6-digit code"
                aria-invalid={Boolean(errors.code)}
                {...register('code')}
              />
              {errors.code ? (
                <p role="alert" className="text-xs font-medium text-destructive">
                  {errors.code.message}
                </p>
              ) : null}
            </div>

            <Button
              type="submit"
              className="w-full"
              disabled={confirmMutation.isPending}
            >
              {confirmMutation.isPending ? (
                <>
                  <LoaderCircle className="animate-spin" aria-hidden="true" />
                  Enabling verification...
                </>
              ) : (
                'Enable two-step verification'
              )}
            </Button>
          </form>
        </div>
      ) : null}
    </AuthCard>
  )
}

export function MfaPage() {
  const { user, challenge } = useAuth()

  if (user) {
    return <Navigate to="/app/dashboard" replace />
  }

  if (!challenge) {
    return <Navigate to="/auth/login" replace />
  }

  if (challenge.status === 'mfa_enrollment_required') {
    return <EnrollMfaForm challenge={challenge} />
  }

  return <VerifyMfaForm challenge={challenge} />
}
