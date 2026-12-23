import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { toast } from 'sonner'

import { api, getErrorMessage } from '@/api/client'
import { pageCountOf } from '@/api/pagination'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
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
import { useAuth } from '@/features/auth/use-auth'
import { formatDateTime, formatEnumLabel } from '@/lib/format'

import { AnnouncementFormDialog } from './announcement-dialogs'
import { AnnouncementStatusBadge } from './communication-badges'
import { useAnnouncements } from './communication-lookups'
import {
  ANNOUNCEMENT_STATUS_VALUES,
  type AnnouncementStatus,
} from './communication-rules'

type Announcement = components['schemas']['AnnouncementResponse']

export function AnnouncementsTab() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canManage = user?.permissions.includes('announcements.manage') ?? false

  const [status, setStatus] = useState<'' | AnnouncementStatus>('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [createOpen, setCreateOpen] = useState(false)
  const [editing, setEditing] = useState<Announcement | null>(null)
  const [publishing, setPublishing] = useState<Announcement | null>(null)
  const [archiving, setArchiving] = useState<Announcement | null>(null)

  const announcementsQuery = useAnnouncements({
    status: status || undefined,
    search,
    page,
  })
  const announcements = announcementsQuery.data?.items ?? []
  const pageCount = pageCountOf(announcementsQuery.data?.total ?? 0)

  const publishMutation = useMutation({
    mutationFn: async (announcement: Announcement) => {
      const { data } = await api.POST(
        '/api/v1/announcements/{announcement_id}/publish',
        { params: { path: { announcement_id: announcement.id } } },
      )
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['communications'] })
      toast.success('Announcement published.')
      setPublishing(null)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const archiveMutation = useMutation({
    mutationFn: async (announcement: Announcement) => {
      const { data } = await api.POST(
        '/api/v1/announcements/{announcement_id}/archive',
        { params: { path: { announcement_id: announcement.id } } },
      )
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['communications'] })
      toast.success('Announcement archived.')
      setArchiving(null)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<Announcement>[] = [
    {
      key: 'title',
      header: 'Announcement',
      className: 'min-w-48 whitespace-normal',
      cell: (announcement) => (
        <div className="space-y-0.5">
          <p className="font-medium">{announcement.title}</p>
          <p className="line-clamp-2 text-xs text-muted-foreground">
            {announcement.message}
          </p>
        </div>
      ),
    },
    {
      key: 'audience',
      header: 'Audience',
      cell: (announcement) =>
        announcement.audience_types.map(formatEnumLabel).join(', ') || '—',
    },
    {
      key: 'status',
      header: 'Status',
      cell: (announcement) => <AnnouncementStatusBadge status={announcement.status} />,
    },
    {
      key: 'publish_at',
      header: 'Publish at',
      cell: (announcement) => formatDateTime(announcement.publish_at),
    },
    {
      key: 'expires_at',
      header: 'Expires',
      cell: (announcement) => formatDateTime(announcement.expires_at),
    },
    {
      key: 'published_at',
      header: 'Published',
      cell: (announcement) => formatDateTime(announcement.published_at),
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (announcement) => {
        if (announcement.status === 'ARCHIVED') {
          return '—'
        }
        return (
          <div className="flex flex-wrap justify-end gap-2">
            {announcement.status === 'DRAFT' ? (
              <>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => setEditing(announcement)}
                >
                  Edit
                </Button>
                <Button
                  type="button"
                  size="sm"
                  onClick={() => setPublishing(announcement)}
                >
                  Publish
                </Button>
              </>
            ) : null}
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => setArchiving(announcement)}
            >
              Archive
            </Button>
          </div>
        )
      },
    })
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Announcements</CardTitle>
          <CardDescription>
            Staff announcements visible to the selected audience after publishing.
          </CardDescription>
          {canManage ? (
            <CardAction>
              <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
                <Plus aria-hidden="true" />
                New announcement
              </Button>
            </CardAction>
          ) : null}
        </CardHeader>
        <CardContent className="space-y-4">
          <SearchForm
            value={searchInput}
            onChange={setSearchInput}
            onSubmit={() => {
              setSearch(searchInput.trim())
              setPage(1)
            }}
            placeholder="Search the title or message"
            ariaLabel="Search announcements"
          />
          {canManage ? (
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
              <label htmlFor="announcement-status" className="text-sm font-medium">
                Status
              </label>
              <Select
                id="announcement-status"
                className="sm:w-48"
                value={status}
                onChange={(event) => {
                  setStatus(event.target.value as '' | AnnouncementStatus)
                  setPage(1)
                }}
              >
                <option value="">All</option>
                {ANNOUNCEMENT_STATUS_VALUES.map((item) => (
                  <option key={item} value={item}>
                    {formatEnumLabel(item)}
                  </option>
                ))}
              </Select>
            </div>
          ) : null}

          <DataTable
            columns={columns}
            rows={announcements}
            getRowId={(announcement) => announcement.id}
            isLoading={announcementsQuery.isLoading}
            error={
              announcementsQuery.error
                ? getErrorMessage(announcementsQuery.error)
                : null
            }
            emptyMessage="No announcements found."
            caption="Announcements"
            page={page}
            pageCount={pageCount}
            onPageChange={setPage}
          />
        </CardContent>
      </Card>

      {createOpen ? (
        <AnnouncementFormDialog
          open
          onOpenChange={(open) => {
            if (!open) {
              setCreateOpen(false)
            }
          }}
        />
      ) : null}

      {editing ? (
        <AnnouncementFormDialog
          announcement={editing}
          open
          onOpenChange={(open) => {
            if (!open) {
              setEditing(null)
            }
          }}
        />
      ) : null}

      {publishing ? (
        <ConfirmDialog
          open
          onOpenChange={(open) => {
            if (!open) {
              setPublishing(null)
            }
          }}
          title="Publish announcement"
          description={`Publish "${publishing.title}"? Staff in the selected audience will see it.`}
          confirmLabel="Publish announcement"
          onConfirm={() => publishMutation.mutate(publishing)}
          isPending={publishMutation.isPending}
        />
      ) : null}

      {archiving ? (
        <ConfirmDialog
          open
          onOpenChange={(open) => {
            if (!open) {
              setArchiving(null)
            }
          }}
          title="Archive announcement"
          description={`Archive "${archiving.title}"? Archived announcements are hidden from staff.`}
          confirmLabel="Archive announcement"
          onConfirm={() => archiveMutation.mutate(archiving)}
          isPending={archiveMutation.isPending}
        />
      ) : null}
    </div>
  )
}
