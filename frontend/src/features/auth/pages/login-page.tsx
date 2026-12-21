import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { Eye, EyeOff, LoaderCircle, Lock, LogIn, Mail } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { AcademyCrest } from '@/features/auth/academy-crest'
import { getRedirectTarget } from '@/features/auth/redirect'
import { useAuth } from '@/features/auth/use-auth'

const REMEMBERED_EMAIL_KEY = 'sms.remembered-email'

function readRememberedEmail(): string {
  try {
    return window.localStorage.getItem(REMEMBERED_EMAIL_KEY) ?? ''
  } catch {
    return ''
  }
}

function writeRememberedEmail(email: string, remember: boolean) {
  try {
    if (remember) {
      window.localStorage.setItem(REMEMBERED_EMAIL_KEY, email)
    } else {
      window.localStorage.removeItem(REMEMBERED_EMAIL_KEY)
    }
  } catch {
    // Storage may be unavailable.
  }
}

const loginSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, 'Enter your email address.')
    .pipe(z.email('Enter a valid email address.')),
  password: z.string().min(1, 'Enter your password.'),
  remember: z.boolean(),
})

type LoginValues = z.infer<typeof loginSchema>

const inputClassName =
  'h-[46px] w-full rounded-[10px] border border-[#CBD5E1] bg-white pr-3.5 pl-11 text-sm text-[#0F172A] outline-none transition placeholder:text-[#94A3B8] focus:border-[#1665D8] focus:ring-2 focus:ring-blue-500 aria-[invalid=true]:border-red-500'

export function LoginPage() {
  const { setUser, setChallenge, clearChallenge } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [formError, setFormError] = useState<string | null>(null)
  const [showPassword, setShowPassword] = useState(false)
  const [initialEmail] = useState(readRememberedEmail)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: initialEmail,
      password: '',
      remember: initialEmail.length > 0,
    },
  })

  const loginMutation = useMutation({
    mutationFn: async (values: LoginValues) => {
      const { data } = await api.POST('/api/v1/auth/login', {
        body: { email: values.email, password: values.password },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (data, values) => {
      setFormError(null)
      writeRememberedEmail(values.email.trim().toLowerCase(), values.remember)
      const redirectTo = getRedirectTarget(location.state)

      if (data.status === 'authenticated' && data.user) {
        clearChallenge()
        setUser(data.user)
        toast.success('Signed in successfully.')
        navigate(redirectTo, { replace: true })
        return
      }

      if (
        (data.status === 'mfa_required' || data.status === 'mfa_enrollment_required') &&
        data.challenge_token
      ) {
        setChallenge({
          token: data.challenge_token,
          status: data.status,
          email: values.email.trim().toLowerCase(),
          redirectTo,
        })
        navigate('/auth/mfa', { replace: true })
        return
      }

      setFormError('The server returned an unexpected login result.')
    },
    onError: (error) => {
      setFormError(getErrorMessage(error))
    },
  })

  const onSubmit = handleSubmit((values) => loginMutation.mutate(values))

  return (
    <div className="flex min-h-svh w-full flex-col bg-white font-sans md:grid md:grid-cols-[42%_58%]">
      <div className="relative h-44 shrink-0 overflow-hidden md:h-auto md:min-h-svh">
        <img
          src="/login-campus.jpg"
          alt="Pinecrest Academy campus"
          className="absolute inset-0 h-full w-full object-cover"
        />
        <div
          className="absolute inset-x-0 bottom-0 h-16 bg-[#0C2340] md:h-[18%] md:min-h-[112px]"
          style={{ clipPath: 'polygon(0 28%, 100% 0, 100% 100%, 0 100%)' }}
          aria-hidden="true"
        />
        <div className="absolute inset-x-0 bottom-0 z-10 flex h-16 flex-col justify-end px-6 pb-4 md:h-[18%] md:min-h-[112px] md:px-8 md:pb-7">
          <p className="text-[15px] leading-none font-medium tracking-wide text-white">
            Learn • Grow • Excel
          </p>
          <span
            className="mt-2 block h-[3px] w-12 rounded-full bg-[#EAB308]"
            aria-hidden="true"
          />
        </div>
      </div>

      <div className="flex flex-1 flex-col bg-white px-6 py-8 sm:px-10 md:min-h-svh md:px-12 md:py-10 lg:px-16 xl:px-24">
        <div className="mx-auto flex w-full max-w-[430px] flex-1 flex-col justify-center">
          <div className="flex flex-col items-center text-center">
            <AcademyCrest className="h-[68px] w-[68px]" />
            <h1 className="mt-2 text-[26px] leading-tight font-bold tracking-tight text-[#0C2340]">
              Pinecrest Academy
            </h1>
            <p className="mt-1 text-[13px] text-[#334155]">
              Knowledge Today, A Brighter Tomorrow
            </p>
            <div className="mt-5 h-px w-full bg-[#E2E8F0]" />
          </div>

          <div className="mt-6 text-center">
            <h2 className="text-[22px] leading-tight font-bold text-[#0C2340]">
              Sign In
            </h2>
            <p className="mt-1 text-[13px] text-[#64748B]">
              Access your school management portal
            </p>
          </div>

          <form onSubmit={onSubmit} noValidate className="mt-6 space-y-4">
            {formError ? (
              <Alert variant="destructive">
                <AlertDescription>{formError}</AlertDescription>
              </Alert>
            ) : null}

            <div>
              <div className="relative">
                <Mail
                  className="pointer-events-none absolute top-1/2 left-3.5 size-[18px] -translate-y-1/2 text-[#64748B]"
                  aria-hidden="true"
                />
                <label htmlFor="login-email" className="sr-only">
                  Email Address
                </label>
                <input
                  id="login-email"
                  type="email"
                  placeholder="Email Address"
                  autoComplete="username"
                  autoFocus
                  aria-invalid={Boolean(errors.email)}
                  className={inputClassName}
                  {...register('email')}
                />
              </div>
              {errors.email ? (
                <p role="alert" className="mt-1.5 text-xs font-medium text-red-600">
                  {errors.email.message}
                </p>
              ) : null}
            </div>

            <div>
              <div className="relative">
                <Lock
                  className="pointer-events-none absolute top-1/2 left-3.5 size-[18px] -translate-y-1/2 text-[#64748B]"
                  aria-hidden="true"
                />
                <label htmlFor="login-password" className="sr-only">
                  Password
                </label>
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  placeholder="Password"
                  autoComplete="current-password"
                  aria-invalid={Boolean(errors.password)}
                  className={`${inputClassName} pr-11`}
                  {...register('password')}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((current) => !current)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  aria-pressed={showPassword}
                  className="absolute top-1/2 right-3 flex size-8 -translate-y-1/2 items-center justify-center rounded-md text-[#64748B] transition-colors hover:text-[#0C2340] focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:outline-none"
                >
                  {showPassword ? (
                    <Eye className="size-[18px]" aria-hidden="true" />
                  ) : (
                    <EyeOff className="size-[18px]" aria-hidden="true" />
                  )}
                </button>
              </div>
              {errors.password ? (
                <p role="alert" className="mt-1.5 text-xs font-medium text-red-600">
                  {errors.password.message}
                </p>
              ) : null}
            </div>

            <div className="flex items-center justify-between gap-3 pt-0.5">
              <label
                htmlFor="login-remember"
                className="flex cursor-pointer items-center gap-2 text-[13px] text-[#334155] select-none"
              >
                <input
                  id="login-remember"
                  type="checkbox"
                  className="size-4 cursor-pointer rounded-[4px] border-[#CBD5E1] accent-[#1665D8]"
                  {...register('remember')}
                />
                Remember me
              </label>
              <Link
                to="/auth/forgot-password"
                className="text-[13px] font-medium text-[#1665D8] transition-colors hover:text-[#1254B8] hover:underline"
              >
                Forgot password?
              </Link>
            </div>

            <button
              type="submit"
              disabled={loginMutation.isPending}
              className="flex h-[46px] w-full items-center justify-center gap-2 rounded-[10px] bg-[#1665D8] text-sm font-semibold text-white transition-colors hover:bg-[#1254B8] focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-70"
            >
              {loginMutation.isPending ? (
                <LoaderCircle className="size-[18px] animate-spin" aria-hidden="true" />
              ) : (
                <LogIn className="size-[18px]" aria-hidden="true" />
              )}
              {loginMutation.isPending ? 'Signing in...' : 'Sign In'}
            </button>
          </form>
        </div>

        <p className="mt-8 text-center text-xs text-[#64748B]">
          © 2027 Pinecrest Academy. All rights reserved.
        </p>
      </div>
    </div>
  )
}
