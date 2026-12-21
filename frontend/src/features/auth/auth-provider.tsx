import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { toast } from 'sonner'

import { api, refreshSession } from '@/api/client'
import { queryClient } from '@/lib/query-client'

import { AuthContext, type AuthStatus, type User } from './auth-context'
import {
  clearStoredChallenge,
  readStoredChallenge,
  writeStoredChallenge,
  type MfaChallenge,
} from './challenge-store'

const SESSION_REFRESH_INTERVAL_MS = 10 * 60 * 1000

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUserState] = useState<User | null>(null)
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [challenge, setChallengeState] = useState<MfaChallenge | null>(() =>
    readStoredChallenge(),
  )
  const userRef = useRef<User | null>(null)
  const signingOutRef = useRef(false)

  const setUser = useCallback((next: User) => {
    userRef.current = next
    setUserState(next)
    setStatus('authenticated')
  }, [])

  const clearAuth = useCallback(() => {
    userRef.current = null
    setUserState(null)
    setStatus('anonymous')
  }, [])

  const setChallenge = useCallback((next: MfaChallenge) => {
    writeStoredChallenge(next)
    setChallengeState(next)
  }, [])

  const clearChallenge = useCallback(() => {
    clearStoredChallenge()
    setChallengeState(null)
  }, [])

  // Load the signed-in user on start. A 401 triggers a refresh attempt first.
  useEffect(() => {
    let cancelled = false
    api
      .GET('/api/v1/auth/me')
      .then(({ data }) => {
        if (cancelled) {
          return
        }
        if (data) {
          setUser(data)
        } else {
          clearAuth()
        }
      })
      .catch(() => {
        if (!cancelled) {
          clearAuth()
        }
      })
    return () => {
      cancelled = true
    }
  }, [setUser, clearAuth])

  const clearLocalSession = useCallback(() => {
    clearAuth()
    clearChallenge()
    queryClient.clear()
  }, [clearAuth, clearChallenge])

  // End the local session and show a message when the server rejects it.
  useEffect(() => {
    const handleUnauthorized = () => {
      const wasAuthenticated = userRef.current !== null
      clearAuth()
      queryClient.clear()
      if (wasAuthenticated && !signingOutRef.current) {
        toast.error('Your session has expired. Sign in again.')
      }
    }
    window.addEventListener('auth:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('auth:unauthorized', handleUnauthorized)
  }, [clearAuth])

  // Keep the short-lived access token fresh while the user is signed in.
  useEffect(() => {
    if (status !== 'authenticated') {
      return
    }
    const timer = window.setInterval(async () => {
      const result = await refreshSession()
      if (result === 'invalid') {
        window.dispatchEvent(new CustomEvent('auth:unauthorized'))
      }
    }, SESSION_REFRESH_INTERVAL_MS)
    return () => window.clearInterval(timer)
  }, [status])

  const refreshUser = useCallback(async () => {
    const { data } = await api.GET('/api/v1/auth/me')
    if (!data) {
      throw new Error('Could not load your account.')
    }
    setUser(data)
    return data
  }, [setUser])

  const signOut = useCallback(async () => {
    signingOutRef.current = true
    try {
      await api.POST('/api/v1/auth/logout')
    } catch {
      // The session may already be gone. Clear the local state anyway.
    } finally {
      signingOutRef.current = false
    }
    clearLocalSession()
    toast.success('Signed out.')
  }, [clearLocalSession])

  const value = useMemo(
    () => ({
      user,
      status,
      challenge,
      setUser,
      setChallenge,
      clearChallenge,
      clearLocalSession,
      refreshUser,
      signOut,
    }),
    [
      user,
      status,
      challenge,
      setUser,
      setChallenge,
      clearChallenge,
      clearLocalSession,
      refreshUser,
      signOut,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
