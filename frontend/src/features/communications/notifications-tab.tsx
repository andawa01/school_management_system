import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { formatDateTime } from '@/lib/format'

import { DeliveryStatusBadge } from './communication-badges'
import { useNotifications } from './communication-lookups'
import { channelLabel } from './communication-rules'
import { NotificationPreferencesPanel } from './notification-preferences-panel'

type Notification = components['schemas']['NotificationResponse']

const PAGE_SIZE = 20

export function NotificationsTab() {
  const queryClient = useQueryClient()
  const [filter, setFilter] = useState('all')
  const [page, setPage] = useState(1)

  const notificationsQuery = useNotifications({
    unreadOnly: filter === 'unread',
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  })
  const result = notificationsQuery.data
  const notifications = result?.items ?? []
  const total = result?.total ?? 0
  const unreadCount = result?.unread_count ?? 0
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE))

  const markAllMutation = useMutation({
    mutationFn: async () => {
      const { data } = await api.POST('/api/v1/notifications/read-all')
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: (data) => {
      void queryClient.invalidateQueries({
        queryKey: ['communications', 'notifications'],
      })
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
      void queryClient.invalidateQueries({
        queryKey: ['communications', 'notifications'],
      })
      toast.success('Notification marked as read.')
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<Notification>[] = [
    {
      key: 'title',
      header: 'Notification',
      className: 'min-w-48 whitespace-normal',
      cell: (notification) => (
        <span className={notification.read_at ? 'font-medium' : 'font-semibold'}>
          {notification.title}
        </span>
      ),
    },
    {
      key: 'message',
      header: 'Message',
      className: 'min-w-64 whitespace-normal',
      cell: (notification) => notification.message,
    },
    {
      key: 'channel',
      header: 'Channel',
      cell: (notification) => channelLabel(notification.channel),
    },
    {
      key: 'delivery',
      header: 'Delivery',
      cell: (notification) => (
        <DeliveryStatusBadge status={notification.delivery_status} />
      ),
    },
    {
      key: 'received',
      header: 'Received',
      cell: (notification) => formatDateTime(notification.created_at),
    },
    {
      key: 'read',
      header: 'Read',
      cell: (notification) =>
        notification.read_at ? (
          formatDateTime(notification.read_at)
        ) : (
          <Badge
            variant="outline"
            className="border-transparent bg-sky-100 text-sky-800"
          >
            Unread
          </Badge>
        ),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (notification) =>
        notification.read_at ? (
          '—'
        ) : (
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={markReadMutation.isPending}
            onClick={() => markReadMutation.mutate(notification.id)}
          >
            Mark read
          </Button>
        ),
    },
  ]

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Notifications</CardTitle>
          <CardDescription>
            {total} notification{total === 1 ? '' : 's'} ·{' '}
            {unreadCount > 0 ? `${unreadCount} unread` : 'all read'}
          </CardDescription>
          <CardAction>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={unreadCount === 0 || markAllMutation.isPending}
              onClick={() => markAllMutation.mutate()}
            >
              Mark all read
            </Button>
          </CardAction>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <label htmlFor="notification-filter" className="text-sm font-medium">
              Show
            </label>
            <Select
              id="notification-filter"
              className="sm:w-48"
              value={filter}
              onChange={(event) => {
                setFilter(event.target.value)
                setPage(1)
              }}
            >
              <option value="all">All notifications</option>
              <option value="unread">Unread only</option>
            </Select>
          </div>

          <DataTable
            columns={columns}
            rows={notifications}
            getRowId={(notification) => notification.id}
            isLoading={notificationsQuery.isLoading}
            error={
              notificationsQuery.error
                ? getErrorMessage(notificationsQuery.error)
                : null
            }
            emptyMessage={
              filter === 'unread' ? 'No unread notifications.' : 'No notifications yet.'
            }
            caption="In-app notifications"
            page={page}
            pageCount={pageCount}
            onPageChange={setPage}
          />
        </CardContent>
      </Card>

      <NotificationPreferencesPanel />
    </div>
  )
}
