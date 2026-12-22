export const AUDIENCE_VALUES = [
  'ALL_STAFF',
  'TEACHING_STAFF',
  'ADMINISTRATIVE_STAFF',
  'FINANCE_STAFF',
] as const

export type AudienceType = (typeof AUDIENCE_VALUES)[number]

export const ANNOUNCEMENT_STATUS_VALUES = ['DRAFT', 'PUBLISHED', 'ARCHIVED'] as const

export type AnnouncementStatus = (typeof ANNOUNCEMENT_STATUS_VALUES)[number]

export const ACADEMIC_EVENT_TYPE_VALUES = [
  'TERM_START',
  'TERM_END',
  'EXAM',
  'MEETING',
  'HOLIDAY',
  'ACTIVITY',
  'OTHER',
] as const

export type AcademicEventType = (typeof ACADEMIC_EVENT_TYPE_VALUES)[number]

export const ACADEMIC_EVENT_STATUS_VALUES = ['DRAFT', 'PUBLISHED', 'CANCELLED'] as const

export type AcademicEventStatus = (typeof ACADEMIC_EVENT_STATUS_VALUES)[number]

export const OUTBOX_STATUS_VALUES = [
  'PENDING',
  'PROCESSING',
  'COMPLETED',
  'FAILED',
] as const

export type OutboxStatus = (typeof OUTBOX_STATUS_VALUES)[number]

export const NOTIFICATION_CHANNEL_VALUES = ['IN_APP', 'SMS', 'EMAIL'] as const

export type NotificationChannel = (typeof NOTIFICATION_CHANNEL_VALUES)[number]

export const DEFAULT_PREFERENCES: Record<NotificationChannel, boolean> = {
  IN_APP: true,
  SMS: false,
  EMAIL: false,
}

export const CHANNEL_LABELS: Record<NotificationChannel, string> = {
  IN_APP: 'In-app notifications',
  SMS: 'SMS',
  EMAIL: 'Email',
}

export function channelLabel(channel: string): string {
  if (channel === 'IN_APP') {
    return 'In-app'
  }
  if (channel === 'SMS') {
    return 'SMS'
  }
  if (channel === 'EMAIL') {
    return 'Email'
  }
  return channel
}

/** Convert an ISO date-time to the value for a datetime-local input. */
export function toDateTimeLocal(value: string | null | undefined): string {
  if (!value) {
    return ''
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return ''
  }
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000)
  return local.toISOString().slice(0, 16)
}

/** Convert a datetime-local input value to an ISO date-time string. */
export function fromDateTimeLocal(value: string): string | null {
  if (!value) {
    return null
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return null
  }
  return date.toISOString()
}
