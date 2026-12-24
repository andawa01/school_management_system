import { useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle, Pencil, Plus, Trash2 } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { DataTable, type DataTableColumn } from '@/components/data-table'
import { SearchForm } from '@/components/search-form'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { useAuth } from '@/features/auth/use-auth'

import { optionalPositiveInt } from './form-rules'
import { StatusBadge } from './status-badge'

type Room = components['schemas']['RoomResponse']

const ROOM_STATUSES = ['AVAILABLE', 'MAINTENANCE', 'CLOSED'] as const
type RoomStatus = (typeof ROOM_STATUSES)[number]

const roomSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, 'Enter a room name.')
    .max(50, 'Use 50 characters or fewer.'),
  capacity: optionalPositiveInt,
  status: z.enum(ROOM_STATUSES),
})

type RoomValues = z.infer<typeof roomSchema>

function RoomDialog({
  room,
  open,
  onOpenChange,
}: {
  room?: Room
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RoomValues>({
    resolver: zodResolver(roomSchema),
    defaultValues: {
      name: room?.name ?? '',
      capacity: room?.capacity != null ? String(room.capacity) : '',
      status: (room?.status as RoomStatus | undefined) ?? 'AVAILABLE',
    },
  })

  const mutation = useMutation({
    mutationFn: async (values: RoomValues) => {
      const body = {
        name: values.name,
        capacity: values.capacity === '' ? null : Number(values.capacity),
        status: values.status,
      }
      if (room) {
        const { data } = await api.PATCH('/api/v1/rooms/{room_id}', {
          params: { path: { room_id: room.id } },
          body,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/rooms', { body })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['academics', 'rooms'] })
      toast.success(room ? 'Room updated.' : 'Room created.')
      onOpenChange(false)
    },
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{room ? 'Edit room' : 'New room'}</DialogTitle>
          <DialogDescription>
            Rooms are used when the timetable assigns classes to spaces.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit((values) => mutation.mutate(values))}
          noValidate
          className="space-y-4"
        >
          {mutation.isError ? (
            <Alert variant="destructive">
              <AlertDescription>{getErrorMessage(mutation.error)}</AlertDescription>
            </Alert>
          ) : null}

          <FormField
            label="Name"
            htmlFor="room-name"
            error={errors.name?.message}
            required
          >
            <Input
              id="room-name"
              placeholder="Room 12"
              autoFocus
              {...register('name')}
            />
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Capacity"
              htmlFor="room-capacity"
              error={errors.capacity?.message}
              hint="Optional."
            >
              <Input
                id="room-capacity"
                type="number"
                min={1}
                inputMode="numeric"
                {...register('capacity')}
              />
            </FormField>
            <FormField
              label="Status"
              htmlFor="room-status"
              error={errors.status?.message}
            >
              <Select id="room-status" {...register('status')}>
                <option value="AVAILABLE">Available</option>
                <option value="MAINTENANCE">Maintenance</option>
                <option value="CLOSED">Closed</option>
              </Select>
            </FormField>
          </div>

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={mutation.isPending}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" />
              ) : null}
              {room ? 'Save changes' : 'Create room'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function RoomsTab() {
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canManage = user?.permissions.includes('settings.manage') ?? false

  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; room: Room } | null
  >(null)
  const [deleteTarget, setDeleteTarget] = useState<Room | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const roomsQuery = useQuery({
    queryKey: ['academics', 'rooms', { search, page }],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/rooms', {
        params: {
          query: { search: search || undefined, page, page_size: PAGE_SIZE },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
  })
  const rooms = roomsQuery.data?.items ?? []
  const pageCount = pageCountOf(roomsQuery.data?.total ?? 0)

  const deleteMutation = useMutation({
    mutationFn: async (room: Room) => {
      await api.DELETE('/api/v1/rooms/{room_id}', {
        params: { path: { room_id: room.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['academics', 'rooms'] })
      toast.success('Room deleted.')
      setDeleteTarget(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
    },
  })

  const columns: DataTableColumn<Room>[] = [
    {
      key: 'name',
      header: 'Name',
      cell: (room) => <span className="font-medium">{room.name}</span>,
    },
    {
      key: 'capacity',
      header: 'Capacity',
      cell: (room) => room.capacity ?? '—',
    },
    {
      key: 'status',
      header: 'Status',
      cell: (room) => <StatusBadge status={room.status} />,
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (room) => (
        <div className="flex justify-end gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Edit ${room.name}`}
            onClick={() => setDialog({ mode: 'edit', room })}
          >
            <Pencil aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Delete ${room.name}`}
            onClick={() => {
              setDeleteError(null)
              setDeleteTarget(room)
            }}
          >
            <Trash2 aria-hidden="true" />
          </Button>
        </div>
      ),
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Rooms</CardTitle>
        <CardDescription>
          Manage teaching spaces and their availability.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setDialog({ mode: 'create' })}
            >
              <Plus aria-hidden="true" />
              New room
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
          placeholder="Search by room name"
          ariaLabel="Search rooms"
        />
        <DataTable
          columns={columns}
          rows={rooms}
          getRowId={(room) => room.id}
          isLoading={roomsQuery.isLoading}
          error={roomsQuery.error ? getErrorMessage(roomsQuery.error) : null}
          emptyMessage={search ? 'No rooms match this search.' : 'No rooms yet.'}
          page={page}
          pageCount={pageCount}
          onPageChange={setPage}
        />
        {!canManage ? (
          <p className="mt-3 text-xs text-muted-foreground">
            Read-only: the settings.manage permission is required to change academic
            structure.
          </p>
        ) : null}
      </CardContent>

      {dialog ? (
        <RoomDialog
          key={dialog.mode === 'edit' ? dialog.room.id : 'new'}
          room={dialog.mode === 'edit' ? dialog.room : undefined}
          open
          onOpenChange={(open) => {
            if (!open) {
              setDialog(null)
            }
          }}
        />
      ) : null}

      <ConfirmDialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open) {
            setDeleteTarget(null)
            setDeleteError(null)
          }
        }}
        title="Delete room"
        description={
          deleteTarget ? `Delete "${deleteTarget.name}"? This cannot be undone.` : ''
        }
        onConfirm={() => {
          if (deleteTarget) {
            deleteMutation.mutate(deleteTarget)
          }
        }}
        isPending={deleteMutation.isPending}
        error={deleteError}
      />
    </Card>
  )
}
