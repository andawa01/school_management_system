import { useQuery } from '@tanstack/react-query'

import { api } from '@/api/client'

import type {
  AcademicEventStatus,
  AnnouncementStatus,
  OutboxStatus,
} from './communication-rules'

export function useNotifications(
  filters: { unreadOnly?: boolean; limit?: number; offset?: number } = {},
) {
  const { unreadOnly, limit = 20, offset = 0 } = filters
  return useQuery({
    queryKey: [
      'communications',
      'notifications',
      unreadOnly ? 'unread' : 'all',
      limit,
      offset,
    ],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/notifications', {
        params: {
          query: {
            unread_only: unreadOnly,
            limit,
            offset,
          },
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
  })
}

export function useNotificationPreferences() {
  return useQuery({
    queryKey: ['communications', 'notification-preferences'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/notifications/preferences')
      return data ?? []
    },
  })
}

export function useOutboxEvents(filters: { status?: OutboxStatus } = {}) {
  const { status } = filters
  return useQuery({
    queryKey: ['communications', 'outbox', status ?? 'all'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/notifications/outbox', {
        params: {
          query: {
            status,
            limit: 100,
            offset: 0,
          },
        },
      })
      return data ?? []
    },
  })
}

export function useAnnouncements(status?: AnnouncementStatus) {
  return useQuery({
    queryKey: ['communications', 'announcements', status ?? 'all'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/announcements', {
        params: { query: { status } },
      })
      return data ?? []
    },
  })
}

export function useAcademicEvents(
  filters: { termId?: string; status?: AcademicEventStatus } = {},
) {
  const { termId, status } = filters
  return useQuery({
    queryKey: ['communications', 'academic-events', termId ?? 'all', status ?? 'all'],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/academic-events', {
        params: {
          query: {
            academic_term_id: termId || undefined,
            status,
          },
        },
      })
      return data ?? []
    },
  })
}
