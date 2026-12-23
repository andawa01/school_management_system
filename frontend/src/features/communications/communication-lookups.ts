import { useQuery } from '@tanstack/react-query'

import { api } from '@/api/client'
import { PAGE_SIZE, totalFromResponse } from '@/api/pagination'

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

export function useOutboxEvents(
  filters: { status?: OutboxStatus; search?: string; page?: number } = {},
) {
  const { status, search, page = 1 } = filters
  return useQuery({
    queryKey: ['communications', 'outbox', status ?? 'all', search ?? '', page],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/notifications/outbox', {
        params: {
          query: {
            status,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
}

export function useAnnouncements(
  filters: { status?: AnnouncementStatus; search?: string; page?: number } = {},
) {
  const { status, search, page = 1 } = filters
  return useQuery({
    queryKey: [
      'communications',
      'announcements',
      status ?? 'all',
      search ?? '',
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/announcements', {
        params: {
          query: {
            status,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
}

export function useAcademicEvents(
  filters: {
    termId?: string
    status?: AcademicEventStatus
    search?: string
    page?: number
  } = {},
) {
  const { termId, status, search, page = 1 } = filters
  return useQuery({
    queryKey: [
      'communications',
      'academic-events',
      termId ?? 'all',
      status ?? 'all',
      search ?? '',
      page,
    ],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/academic-events', {
        params: {
          query: {
            academic_term_id: termId || undefined,
            status,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
}
