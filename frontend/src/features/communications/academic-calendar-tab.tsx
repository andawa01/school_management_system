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
import { useAllTerms } from '@/features/assessments/assessment-lookups'
import { useAuth } from '@/features/auth/use-auth'
import { formatDateTime, formatEnumLabel } from '@/lib/format'

import { AcademicEventStatusBadge } from './communication-badges'
import { useAcademicEvents } from './communication-lookups'
import {
  ACADEMIC_EVENT_STATUS_VALUES,
  type AcademicEventStatus,
} from './communication-rules'
import { AcademicEventFormDialog } from './event-dialogs'

type AcademicEvent = components['schemas']['AcademicEventResponse']

export function AcademicCalendarTab() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canManage = user?.permissions.includes('academic_events.manage') ?? false
  const { years, terms } = useAllTerms()

  const [termId, setTermId] = useState('')
  const [status, setStatus] = useState<'' | AcademicEventStatus>('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [createOpen, setCreateOpen] = useState(false)
  const [editing, setEditing] = useState<AcademicEvent | null>(null)
  const [publishing, setPublishing] = useState<AcademicEvent | null>(null)
  const [cancelling, setCancelling] = useState<AcademicEvent | null>(null)

  const eventsQuery = useAcademicEvents({
    termId: termId || undefined,
    status: status || undefined,
    search,
    page,
  })
  const events = eventsQuery.data?.items ?? []
  const pageCount = pageCountOf(eventsQuery.data?.total ?? 0)

  const termLabel = (termKey: string | null) => {
    if (!termKey) {
      return 'Not linked'
    }
    const term = terms.find((row) => row.id === termKey)
    if (!term) {
      return 'Term'
    }
    const year = years.find((row) => row.id === term.academic_year_id)
    return `${year ? `${year.name} · ` : ''}Term ${term.term_number} · ${term.name}`
  }

  const publishMutation = useMutation({
    mutationFn: async (event: AcademicEvent) => {
      const { data } = await api.POST('/api/v1/academic-events/{event_id}/publish', {
        params: { path: { event_id: event.id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['communications'] })
      toast.success('Academic event published.')
      setPublishing(null)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const cancelMutation = useMutation({
    mutationFn: async (event: AcademicEvent) => {
      const { data } = await api.POST('/api/v1/academic-events/{event_id}/cancel', {
        params: { path: { event_id: event.id } },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['communications'] })
      toast.success('Academic event cancelled.')
      setCancelling(null)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<AcademicEvent>[] = [
    {
      key: 'title',
      header: 'Event',
      className: 'min-w-48 whitespace-normal',
      cell: (event) => (
        <div className="space-y-0.5">
          <p className="font-medium">{event.title}</p>
          {event.description ? (
            <p className="line-clamp-2 text-xs text-muted-foreground">
              {event.description}
            </p>
          ) : null}
        </div>
      ),
    },
    {
      key: 'type',
      header: 'Type',
      cell: (event) => formatEnumLabel(event.event_type),
    },
    {
      key: 'term',
      header: 'Term',
      cell: (event) => termLabel(event.academic_term_id),
    },
    {
      key: 'start',
      header: 'Starts',
      cell: (event) => formatDateTime(event.start_at),
    },
    {
      key: 'end',
      header: 'Ends',
      cell: (event) => formatDateTime(event.end_at),
    },
    {
      key: 'location',
      header: 'Location',
      cell: (event) => event.location ?? '—',
    },
    {
      key: 'audience',
      header: 'Audience',
      cell: (event) => formatEnumLabel(event.audience),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (event) => <AcademicEventStatusBadge status={event.status} />,
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (event) => {
        if (event.status === 'CANCELLED') {
          return '—'
        }
        return (
          <div className="flex flex-wrap justify-end gap-2">
            {event.status === 'DRAFT' ? (
              <>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => setEditing(event)}
                >
                  Edit
                </Button>
                <Button type="button" size="sm" onClick={() => setPublishing(event)}>
                  Publish
                </Button>
              </>
            ) : null}
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => setCancelling(event)}
            >
              Cancel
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
          <CardTitle>Academic calendar</CardTitle>
          <CardDescription>
            Events such as term starts, exams, meetings and holidays. Published events
            are visible to the selected audience.
          </CardDescription>
          {canManage ? (
            <CardAction>
              <Button type="button" size="sm" onClick={() => setCreateOpen(true)}>
                <Plus aria-hidden="true" />
                New event
              </Button>
            </CardAction>
          ) : null}
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <label htmlFor="event-term-filter" className="text-sm font-medium">
              Term
            </label>
            <Select
              id="event-term-filter"
              className="sm:w-64"
              value={termId}
              onChange={(event) => {
                setTermId(event.target.value)
                setPage(1)
              }}
            >
              <option value="">All terms</option>
              {terms.map((term) => (
                <option key={term.id} value={term.id}>
                  {termLabel(term.id)}
                </option>
              ))}
            </Select>

            {canManage ? (
              <>
                <label htmlFor="event-status-filter" className="text-sm font-medium">
                  Status
                </label>
                <Select
                  id="event-status-filter"
                  className="sm:w-48"
                  value={status}
                  onChange={(event) => {
                    setStatus(event.target.value as '' | AcademicEventStatus)
                    setPage(1)
                  }}
                >
                  <option value="">All</option>
                  {ACADEMIC_EVENT_STATUS_VALUES.map((item) => (
                    <option key={item} value={item}>
                      {formatEnumLabel(item)}
                    </option>
                  ))}
                </Select>
              </>
            ) : null}
          </div>

          <SearchForm
            value={searchInput}
            onChange={setSearchInput}
            onSubmit={() => {
              setSearch(searchInput.trim())
              setPage(1)
            }}
            placeholder="Search the title, description or location"
            ariaLabel="Search academic events"
          />

          <DataTable
            columns={columns}
            rows={events}
            getRowId={(event) => event.id}
            isLoading={eventsQuery.isLoading}
            error={eventsQuery.error ? getErrorMessage(eventsQuery.error) : null}
            emptyMessage="No academic calendar events found."
            caption="Academic calendar events"
            page={page}
            pageCount={pageCount}
            onPageChange={setPage}
          />
        </CardContent>
      </Card>

      {createOpen ? (
        <AcademicEventFormDialog
          open
          onOpenChange={(open) => {
            if (!open) {
              setCreateOpen(false)
            }
          }}
        />
      ) : null}

      {editing ? (
        <AcademicEventFormDialog
          event={editing}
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
          title="Publish academic event"
          description={`Publish "${publishing.title}"? It becomes visible to ${formatEnumLabel(publishing.audience)} immediately.`}
          confirmLabel="Publish event"
          onConfirm={() => publishMutation.mutate(publishing)}
          isPending={publishMutation.isPending}
        />
      ) : null}

      {cancelling ? (
        <ConfirmDialog
          open
          onOpenChange={(open) => {
            if (!open) {
              setCancelling(null)
            }
          }}
          title="Cancel academic event"
          description={`Cancel "${cancelling.title}"? Staff will no longer see it on the calendar.`}
          confirmLabel="Cancel event"
          onConfirm={() => cancelMutation.mutate(cancelling)}
          isPending={cancelMutation.isPending}
        />
      ) : null}
    </div>
  )
}
