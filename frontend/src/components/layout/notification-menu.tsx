import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, CheckCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useAuth } from '@/features/auth/use-auth'
import { formatDateTime } from '@/lib/format'
import { cn } from '@/lib/utils'

const RECENT_LIMIT = 5

export function NotificationMenu() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canRead = user?.permissions.includes('notifications.read') ?? false

  const notificationsQuery = useQuery({
    queryKey: ['communications', 'notifications', 'recent', RECENT_LIMIT],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/notifications', {
        params: { query: { limit: RECENT_LIMIT, offset: 0 } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    enabled: canRead,
  })

  const notifications = notificationsQuery.data?.items ?? []
  const unreadCount = notificationsQuery.data?.unread_count ?? 0

  const invalidate = () =>
    queryClient.invalidateQueries({
      queryKey: ['communications', 'notifications'],
    })

  const markAllMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.POST('/api/v1/notifications/read-all')
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (data) => {
      void invalidate()
      const label = data.updated === 1 ? 'notification' : 'notifications'
      toast.success(`${data.updated} ${label} marked as read.`)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const markReadMutation = useMutation({
    mutationFn: async (notificationId: string) => {
      const { data } = await api.POST('/api/v1/notifications/{notification_id}/read', {
        params: { path: { notification_id: notificationId } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void invalidate()
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  if (!canRead) {
    return (
      <button
        type="button"
        aria-label="Notifications"
        className="relative flex h-9 w-9 items-center justify-center rounded-md hover:bg-gray-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1665D8]"
      >
        <Bell className="h-5 w-5 text-[#334155]" aria-hidden="true" />
      </button>
    )
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label={
            unreadCount > 0 ? `Notifications, ${unreadCount} unread` : 'Notifications'
          }
          className="relative flex h-9 w-9 items-center justify-center rounded-md hover:bg-gray-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1665D8]"
        >
          <Bell className="h-5 w-5 text-[#334155]" aria-hidden="true" />
          {unreadCount > 0 ? (
            <span
              aria-hidden="true"
              className="absolute right-0 top-0 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#EF4444] px-1 text-[10px] font-bold text-white"
            >
              {unreadCount > 9 ? '9+' : unreadCount}
            </span>
          ) : null}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-80 p-0">
        <div className="flex items-center justify-between px-3 py-2">
          <span className="text-sm font-semibold text-slate-900">Notifications</span>
          {unreadCount > 0 ? (
            <button
              type="button"
              onClick={() => markAllMutation.mutate()}
              disabled={markAllMutation.isPending}
              className="inline-flex items-center gap-1 text-xs font-medium text-[#1665D8] hover:underline disabled:opacity-50"
            >
              <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Mark all read
            </button>
          ) : null}
        </div>
        <DropdownMenuSeparator className="my-0" />
        {notificationsQuery.isLoading ? (
          <p className="px-3 py-4 text-sm text-slate-500">Loading notifications...</p>
        ) : notificationsQuery.error ? (
          <p className="px-3 py-4 text-sm text-red-600">
            {getErrorMessage(notificationsQuery.error)}
          </p>
        ) : notifications.length === 0 ? (
          <p className="px-3 py-4 text-sm text-slate-500">No notifications yet.</p>
        ) : (
          <div className="max-h-80 overflow-y-auto py-1">
            {notifications.map((notification) => {
              const unread = notification.read_at === null
              return (
                <DropdownMenuItem
                  key={notification.id}
                  onSelect={() => {
                    if (unread) {
                      markReadMutation.mutate(notification.id)
                    }
                  }}
                  className={cn(
                    'flex cursor-pointer items-start gap-2 px-3 py-2',
                    unread ? 'bg-blue-50/50' : '',
                  )}
                >
                  <span
                    aria-hidden="true"
                    className={cn(
                      'mt-1.5 h-2 w-2 shrink-0 rounded-full',
                      unread ? 'bg-[#1665D8]' : 'bg-transparent',
                    )}
                  />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium text-slate-900">
                      {notification.title}
                    </span>
                    <span className="line-clamp-2 block text-xs text-slate-600">
                      {notification.message}
                    </span>
                    <span className="mt-0.5 block text-[11px] text-slate-400">
                      {formatDateTime(notification.created_at)}
                    </span>
                  </span>
                </DropdownMenuItem>
              )
            })}
          </div>
        )}
        <DropdownMenuSeparator className="my-0" />
        <DropdownMenuItem asChild className="cursor-pointer justify-center">
          <Link
            to="/app/communications"
            className="w-full text-center text-sm font-medium text-[#1665D8]"
          >
            View all notifications
          </Link>
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
