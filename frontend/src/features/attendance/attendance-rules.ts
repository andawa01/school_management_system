import type { components } from '@/api/schema'

type AttendanceStatus = components['schemas']['AttendanceRecordEntry']['status']

export const ATTENDANCE_STATUSES: AttendanceStatus[] = [
  'PRESENT',
  'ABSENT',
  'LATE',
  'EXCUSED',
  'HALF_DAY',
]

export function formatAttendanceStatus(status: string): string {
  const words = status.toLowerCase().replaceAll('_', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

/** The backend only lets a school admin or head teacher review corrections. */
export function isAttendanceReviewer(user: {
  roles: string[]
  permissions: string[]
}): boolean {
  const roleAllowed =
    user.roles.includes('SCHOOL_ADMIN') || user.roles.includes('HEAD_TEACHER')
  return roleAllowed && user.permissions.includes('attendance.correct.approve')
}

export function toTimeValue(value: string): string {
  return value.length === 5 ? `${value}:00` : value
}

export function formatTimeValue(value: string | null | undefined): string {
  return value ? value.slice(0, 5) : ''
}
