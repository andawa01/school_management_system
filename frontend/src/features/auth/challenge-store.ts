export type MfaChallengeStatus = 'mfa_required' | 'mfa_enrollment_required'

export interface MfaChallenge {
  token: string
  status: MfaChallengeStatus
  email?: string
  redirectTo?: string
}

const STORAGE_KEY = 'sms.mfa-challenge'

export function readStoredChallenge(): MfaChallenge | null {
  if (typeof sessionStorage === 'undefined') {
    return null
  }
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY)
    if (!raw) {
      return null
    }
    const parsed = JSON.parse(raw) as Partial<MfaChallenge>
    if (
      typeof parsed.token !== 'string' ||
      (parsed.status !== 'mfa_required' && parsed.status !== 'mfa_enrollment_required')
    ) {
      return null
    }
    return {
      token: parsed.token,
      status: parsed.status,
      email: typeof parsed.email === 'string' ? parsed.email : undefined,
      redirectTo: typeof parsed.redirectTo === 'string' ? parsed.redirectTo : undefined,
    }
  } catch {
    return null
  }
}

export function writeStoredChallenge(challenge: MfaChallenge): void {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(challenge))
  } catch {
    // Storage may be unavailable (for example in private mode).
  }
}

export function clearStoredChallenge(): void {
  try {
    sessionStorage.removeItem(STORAGE_KEY)
  } catch {
    // Storage may be unavailable.
  }
}
