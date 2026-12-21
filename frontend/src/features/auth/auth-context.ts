import { createContext } from 'react'

import type { components } from '@/api/schema'

import type { MfaChallenge } from './challenge-store'

export type User = components['schemas']['UserResponse']

export type AuthStatus = 'loading' | 'authenticated' | 'anonymous'

export interface AuthContextValue {
  user: User | null
  status: AuthStatus
  challenge: MfaChallenge | null
  setUser: (user: User) => void
  setChallenge: (challenge: MfaChallenge) => void
  clearChallenge: () => void
  clearLocalSession: () => void
  refreshUser: () => Promise<User>
  signOut: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
