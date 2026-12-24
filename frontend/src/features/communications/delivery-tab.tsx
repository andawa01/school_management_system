import { useState } from 'react'

import { getErrorMessage } from '@/api/client'
import { pageCountOf } from '@/api/pagination'
import type { components } from '@/api/schema'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Select } from '@/components/ui/select'
import { formatDateTime, formatEnumLabel } from '@/lib/format'

import { DeliveryStatusBadge, OutboxStatusBadge } from './communication-badges'
import { useOutboxEvents } from './communication-lookups'
import {
  OUTBOX_STATUS_VALUES,
  channelLabel,
  type OutboxStatus,
} from './communication-rules'

type OutboxEvent = components['schemas']['OutboxEventResponse']

export function DeliveryTab() {
  const [status, setStatus] = useState<'' | OutboxStatus>('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<OutboxEvent | null>(null)

  const outboxQuery = useOutboxEvents({
    status: status || undefined,
    search,
    page,
  })
  const events = outboxQuery.data?.items ?? []
  const pageCount = pageCountOf(outboxQuery.data?.total ?? 0)

  const columns: DataTableColumn<OutboxEvent>[] = [
    {
      key: 'event',
      header: 'Event',
      className: 'min-w-48 whitespace-normal',
      cell: (event) => (
        <div className="space-y-0.5">
          <p className="font-medium">{formatEnumLabel(event.event_type)}</p>
          <p className="text-xs text-muted-foreground">{event.idempotency_key}</p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      cell: (event) => <OutboxStatusBadge status={event.status} />,
    },
    {
      key: 'attempts',
      header: 'Attempts',
      cell: (event) => event.attempts,
    },
    {
      key: 'notifications',
      header: 'Notifications',
      cell: (event) => event.notifications.length,
    },
    {
      key: 'created',
      header: 'Created',
      cell: (event) => formatDateTime(event.created_at),
    },
    {
      key: 'processed',
      header: 'Processed',
      cell: (event) => formatDateTime(event.processed_at),
    },
    {
      key: 'last_error',
      header: 'Last error',
      className: 'min-w-48 whitespace-normal',
      cell: (event) => event.last_error ?? '—',
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (event) => (
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => setSelected(event)}
        >
          View
        </Button>
      ),
    },
  ]

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Notification delivery status</CardTitle>
          <CardDescription>
            Outbox events and per-recipient delivery attempts for authorized
            administrators.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <label htmlFor="outbox-status" className="text-sm font-medium">
              Status
            </label>
            <Select
              id="outbox-status"
              className="sm:w-48"
              value={status}
              onChange={(event) => {
                setStatus(event.target.value as '' | OutboxStatus)
                setPage(1)
              }}
            >
              <option value="">All</option>
              {OUTBOX_STATUS_VALUES.map((item) => (
                <option key={item} value={item}>
                  {formatEnumLabel(item)}
                </option>
              ))}
            </Select>
          </div>

          <SearchForm
            value={searchInput}
            onChange={setSearchInput}
            onSubmit={() => {
              setSearch(searchInput.trim())
              setPage(1)
            }}
            placeholder="Search the event type or key"
            ariaLabel="Search outbox events"
          />

          <DataTable
            columns={columns}
            rows={events}
            getRowId={(event) => event.id}
            isLoading={outboxQuery.isLoading}
            error={outboxQuery.error ? getErrorMessage(outboxQuery.error) : null}
            emptyMessage="No outbox events found."
            caption="Notification outbox events"
            page={page}
            pageCount={pageCount}
            onPageChange={setPage}
          />
        </CardContent>
      </Card>

      <Dialog
        open={selected !== null}
        onOpenChange={(open) => {
          if (!open) {
            setSelected(null)
          }
        }}
      >
        <DialogContent className="sm:max-w-2xl">
          {selected ? (
            <>
              <DialogHeader>
                <DialogTitle>{formatEnumLabel(selected.event_type)}</DialogTitle>
                <DialogDescription>
                  Outbox event {selected.id} · status {formatEnumLabel(selected.status)}
                </DialogDescription>
              </DialogHeader>

              <div className="max-h-[60vh] space-y-4 overflow-y-auto">
                {selected.notifications.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    No notifications generated yet.
                  </p>
                ) : (
                  selected.notifications.map((notification) => (
                    <div
                      key={notification.id}
                      className="space-y-2 rounded-md border p-3"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <p className="font-medium">{notification.title}</p>
                          <p className="text-xs text-muted-foreground">
                            {channelLabel(notification.channel)} ·{' '}
                            {notification.recipient_email ??
                              notification.recipient_user_id}
                          </p>
                        </div>
                        <DeliveryStatusBadge status={notification.delivery_status} />
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Sent: {formatDateTime(notification.sent_at)} · Read:{' '}
                        {formatDateTime(notification.read_at)}
                      </p>
                      {notification.attempts.length > 0 ? (
                        <ul className="space-y-1 text-xs">
                          {notification.attempts.map((attempt) => (
                            <li
                              key={attempt.attempt_number}
                              className="rounded bg-muted/50 px-2 py-1"
                            >
                              Attempt {attempt.attempt_number}:{' '}
                              {formatEnumLabel(attempt.status)} ·{' '}
                              {formatDateTime(attempt.attempted_at)}
                              {attempt.error_message
                                ? ` · ${attempt.error_message}`
                                : ''}
                              {attempt.provider_reference
                                ? ` · ${attempt.provider_reference}`
                                : ''}
                            </li>
                          ))}
                        </ul>
                      ) : null}
                    </div>
                  ))
                )}
              </div>
            </>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  )
}
