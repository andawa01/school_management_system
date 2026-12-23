import { useEffect, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LoaderCircle, Pencil, Plus, Trash2 } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { api, getErrorMessage } from '@/api/client'
import type { components } from '@/api/schema'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { PAGE_SIZE, pageCountOf, totalFromResponse } from '@/api/pagination'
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
import { formatDate, todayIsoDate } from '@/lib/format'

import {
  staffName,
  useClassSectionNames,
  useClassSections,
  useRoomsList,
  useStaffList,
  useSubjectsList,
} from '@/features/enrollment/lookups'

import { DAY_NAMES, formatTime } from './timetable-format'
import { TimetableGrid } from './timetable-grid'

type TimetableSlot = components['schemas']['TimetableSlotResponse']
type TimetableSlotView = components['schemas']['TimetableSlotView']
type ClassSubjectAssignment = components['schemas']['ClassSubjectAssignmentResponse']
type AcademicYear = components['schemas']['AcademicYearResponse']
type Subject = components['schemas']['SubjectResponse']
type Room = components['schemas']['RoomResponse']
type Staff = components['schemas']['StaffResponse']

function toTimeValue(value: string): string {
  return value.length === 5 ? `${value}:00` : value
}

const slotSchema = z
  .object({
    class_subject_assignment_id: z
      .string()
      .min(1, 'Choose a class subject assignment.'),
    room_id: z.string(),
    day_of_week: z.string().min(1, 'Choose a day.'),
    start_time: z.string().min(1, 'Enter a start time.'),
    end_time: z.string().min(1, 'Enter an end time.'),
    effective_from: z.string().min(1, 'Choose a start date.'),
    effective_to: z.string(),
  })
  .refine(
    (values) =>
      !values.start_time || !values.end_time || values.end_time > values.start_time,
    {
      message: 'The end time must be after the start time.',
      path: ['end_time'],
    },
  )
  .refine(
    (values) =>
      !values.effective_from ||
      !values.effective_to ||
      values.effective_to >= values.effective_from,
    {
      message: 'The end date must be on or after the start date.',
      path: ['effective_to'],
    },
  )

type SlotValues = z.infer<typeof slotSchema>

function SlotDialog({
  slot,
  assignments,
  subjects,
  staff,
  rooms,
  open,
  onOpenChange,
}: {
  slot?: TimetableSlot
  assignments: ClassSubjectAssignment[]
  subjects: Subject[]
  staff: Staff[]
  rooms: Room[]
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const isEdit = slot !== undefined
  const editableAssignments = assignments.filter(
    (assignment) =>
      assignment.effective_to === null || assignment.effective_to >= todayIsoDate(),
  )
  const firstAssignment = assignments[0]

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<SlotValues>({
    resolver: zodResolver(slotSchema),
    defaultValues: {
      class_subject_assignment_id:
        slot?.class_subject_assignment_id ?? firstAssignment?.id ?? '',
      room_id: slot?.room_id ?? '',
      day_of_week: String(slot?.day_of_week ?? 1),
      start_time: slot ? formatTime(slot.start_time) : '08:00',
      end_time: slot ? formatTime(slot.end_time) : '09:00',
      effective_from:
        slot?.effective_from ?? firstAssignment?.effective_from ?? todayIsoDate(),
      effective_to: slot?.effective_to ?? '',
    },
  })

  const assignmentId = watch('class_subject_assignment_id')
  const effectiveFrom = watch('effective_from')
  const selectedAssignment = assignments.find(
    (assignment) => assignment.id === assignmentId,
  )

  useEffect(() => {
    if (!isEdit && selectedAssignment && !effectiveFrom) {
      setValue('effective_from', selectedAssignment.effective_from)
    }
  }, [isEdit, selectedAssignment, effectiveFrom, setValue])

  const mutation = useMutation({
    mutationFn: async (values: SlotValues) => {
      const common = {
        room_id: values.room_id || null,
        day_of_week: Number(values.day_of_week),
        start_time: toTimeValue(values.start_time),
        end_time: toTimeValue(values.end_time),
        effective_from: values.effective_from,
        effective_to: values.effective_to || null,
      }
      if (slot) {
        const { data } = await api.PATCH('/api/v1/timetable/slots/{slot_id}', {
          params: { path: { slot_id: slot.id } },
          body: common,
        })
        if (!data) {
          throw new Error('The server returned an empty response.')
        }
        return data
      }
      const { data } = await api.POST('/api/v1/timetable/slots', {
        body: {
          ...common,
          class_subject_assignment_id: values.class_subject_assignment_id,
        },
      })
      if (!data) {
        throw new Error('The server returned an empty response.')
      }
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['timetable'] })
      toast.success(slot ? 'Lesson updated.' : 'Lesson added to the timetable.')
      onOpenChange(false)
    },
    onError: (error) => {
      toast.error(getErrorMessage(error))
    },
  })

  const subjectName = (subjectId: string) =>
    subjects.find((subject) => subject.id === subjectId)?.name ?? 'Subject'

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{slot ? 'Edit lesson' : 'Add lesson'}</DialogTitle>
          <DialogDescription>
            The server stops teacher, class and room conflicts. Dates must stay inside
            the assignment period and the academic year.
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
            label="Class subject assignment"
            htmlFor="slot-assignment"
            error={errors.class_subject_assignment_id?.message}
            required
          >
            <Select
              id="slot-assignment"
              autoFocus
              disabled={isEdit}
              {...register('class_subject_assignment_id')}
            >
              <option value="">Choose an assignment</option>
              {(slot ? assignments : editableAssignments).map((assignment) => (
                <option key={assignment.id} value={assignment.id}>
                  {subjectName(assignment.subject_id)} ·{' '}
                  {staffName(staff, assignment.staff_id)}
                </option>
              ))}
            </Select>
          </FormField>

          {selectedAssignment ? (
            <p className="text-xs text-muted-foreground">
              Assignment period: {formatDate(selectedAssignment.effective_from)} to{' '}
              {selectedAssignment.effective_to
                ? formatDate(selectedAssignment.effective_to)
                : 'year end'}
              .
            </p>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-3">
            <FormField
              label="Day"
              htmlFor="slot-day"
              error={errors.day_of_week?.message}
              required
            >
              <Select id="slot-day" {...register('day_of_week')}>
                {DAY_NAMES.map((day, index) => (
                  <option key={day} value={index + 1}>
                    {day}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField
              label="Start time"
              htmlFor="slot-start"
              error={errors.start_time?.message}
              required
            >
              <Input id="slot-start" type="time" {...register('start_time')} />
            </FormField>
            <FormField
              label="End time"
              htmlFor="slot-end"
              error={errors.end_time?.message}
              required
            >
              <Input id="slot-end" type="time" {...register('end_time')} />
            </FormField>
          </div>

          <FormField label="Room" htmlFor="slot-room" error={errors.room_id?.message}>
            <Select id="slot-room" {...register('room_id')}>
              <option value="">No room</option>
              {rooms.map((room) => (
                <option key={room.id} value={room.id}>
                  {room.name}
                  {room.status !== 'AVAILABLE' ? ` (${room.status.toLowerCase()})` : ''}
                </option>
              ))}
            </Select>
          </FormField>

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label="Effective from"
              htmlFor="slot-from"
              error={errors.effective_from?.message}
              required
            >
              <Input id="slot-from" type="date" {...register('effective_from')} />
            </FormField>
            <FormField
              label="Effective to"
              htmlFor="slot-to"
              error={errors.effective_to?.message}
              hint="Optional. Set an end date to end a started lesson."
            >
              <Input id="slot-to" type="date" {...register('effective_to')} />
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
              {slot ? 'Save changes' : 'Add lesson'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function ClassTimetableTab({
  year,
  canManage,
}: {
  year: AcademicYear
  canManage: boolean
}) {
  const queryClient = useQueryClient()
  const [sectionId, setSectionId] = useState('')
  const [date, setDate] = useState(todayIsoDate())
  const [dialog, setDialog] = useState<
    { mode: 'create' } | { mode: 'edit'; slot: TimetableSlot } | null
  >(null)
  const [deleteTarget, setDeleteTarget] = useState<TimetableSlot | null>(null)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const sectionsQuery = useClassSections()
  const sections = sectionsQuery.data ?? []
  const { names: sectionNames } = useClassSectionNames()
  const selectedSection =
    sections.find((section) => section.id === sectionId) ??
    sections.find((section) => section.is_active) ??
    sections[0] ??
    null

  const subjectsQuery = useSubjectsList()
  const subjects = subjectsQuery.data ?? []
  const staffQuery = useStaffList(canManage)
  const staff = staffQuery.data ?? []
  const roomsQuery = useRoomsList(canManage)
  const rooms = roomsQuery.data ?? []

  const gridQuery = useQuery({
    queryKey: ['timetable', 'class', year.id, selectedSection?.id, date],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/timetable/classes/{section_id}', {
        params: {
          path: { section_id: selectedSection?.id ?? '' },
          query: { academic_year_id: year.id, on_date: date },
        },
      })
      return data ?? []
    },
    enabled: selectedSection !== null,
  })

  const assignmentsQuery = useQuery({
    queryKey: ['timetable', 'assignments', year.id, selectedSection?.id],
    queryFn: async () => {
      const { data } = await api.GET('/api/v1/timetable/assignments', {
        params: {
          query: {
            academic_year_id: year.id,
            class_section_id: selectedSection?.id,
          },
        },
      })
      return data ?? []
    },
    enabled: selectedSection !== null,
  })
  const assignments = assignmentsQuery.data ?? []

  const slotsQuery = useQuery({
    queryKey: ['timetable', 'slots', year.id, selectedSection?.id, search, page],
    queryFn: async () => {
      const { data, response } = await api.GET('/api/v1/timetable/slots', {
        params: {
          query: {
            academic_year_id: year.id,
            class_section_id: selectedSection?.id,
            search: search || undefined,
            page,
            page_size: PAGE_SIZE,
          },
        },
      })
      const rows = data ?? []
      return { items: rows, total: totalFromResponse(response, rows) }
    },
    enabled: selectedSection !== null && canManage,
  })
  const slots = slotsQuery.data?.items ?? []
  const pageCount = pageCountOf(slotsQuery.data?.total ?? 0)

  const deleteMutation = useMutation({
    mutationFn: async (slot: TimetableSlot) => {
      await api.DELETE('/api/v1/timetable/slots/{slot_id}', {
        params: { path: { slot_id: slot.id } },
      })
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['timetable'] })
      toast.success('Lesson deleted.')
      setDeleteTarget(null)
      setDeleteError(null)
    },
    onError: (error) => {
      setDeleteError(getErrorMessage(error))
      toast.error(getErrorMessage(error))
    },
  })

  const assignmentsById = new Map(
    assignments.map((assignment) => [assignment.id, assignment]),
  )
  const subjectsById = new Map(subjects.map((subject) => [subject.id, subject.name]))
  const staffById = new Map(staff.map((member) => [member.id, member]))

  const columns: DataTableColumn<TimetableSlot>[] = [
    {
      key: 'day',
      header: 'Day',
      cell: (slot) => DAY_NAMES[slot.day_of_week - 1] ?? '—',
    },
    {
      key: 'time',
      header: 'Time',
      cell: (slot) => `${formatTime(slot.start_time)}–${formatTime(slot.end_time)}`,
    },
    {
      key: 'subject',
      header: 'Subject',
      cell: (slot) => {
        const assignment = assignmentsById.get(slot.class_subject_assignment_id)
        return (
          <span className="font-medium">
            {assignment
              ? (subjectsById.get(assignment.subject_id) ?? 'Subject')
              : 'Unknown subject'}
          </span>
        )
      },
    },
    {
      key: 'teacher',
      header: 'Teacher',
      cell: (slot) => {
        const assignment = assignmentsById.get(slot.class_subject_assignment_id)
        if (!assignment) {
          return '—'
        }
        return staffById.get(assignment.staff_id)
          ? `${staffById.get(assignment.staff_id)?.person.first_name} ${staffById.get(assignment.staff_id)?.person.last_name}`
          : 'Unknown'
      },
    },
    {
      key: 'room',
      header: 'Room',
      cell: (slot) =>
        slot.room_id
          ? (rooms.find((room) => room.id === slot.room_id)?.name ?? 'Unknown room')
          : '—',
    },
    {
      key: 'period',
      header: 'Effective period',
      cell: (slot) => (
        <span className="text-muted-foreground">
          {formatDate(slot.effective_from)} to{' '}
          {slot.effective_to ? formatDate(slot.effective_to) : 'year end'}
        </span>
      ),
    },
  ]

  if (canManage) {
    columns.push({
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'text-right',
      cell: (slot) => (
        <div className="flex justify-end gap-1">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={`Edit lesson on ${DAY_NAMES[slot.day_of_week - 1] ?? 'this day'}`}
            onClick={() => setDialog({ mode: 'edit', slot })}
          >
            <Pencil aria-hidden="true" />
          </Button>
          {slot.effective_from > todayIsoDate() ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label="Delete lesson"
              onClick={() => {
                setDeleteError(null)
                setDeleteTarget(slot)
              }}
            >
              <Trash2 aria-hidden="true" />
            </Button>
          ) : null}
        </div>
      ),
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Class timetable · {year.name}</CardTitle>
        <CardDescription>
          Weekly view for one class on a date, plus the lesson history for the year.
        </CardDescription>
        {canManage ? (
          <CardAction>
            <Button
              type="button"
              size="sm"
              onClick={() => setDialog({ mode: 'create' })}
              disabled={assignments.length === 0}
              title={
                assignments.length === 0
                  ? 'Add a class subject assignment first.'
                  : undefined
              }
            >
              <Plus aria-hidden="true" />
              Add lesson
            </Button>
          </CardAction>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 sm:flex-row">
          <Select
            aria-label="Choose a class section"
            className="sm:w-72"
            value={selectedSection?.id ?? ''}
            onChange={(event) => setSectionId(event.target.value)}
            disabled={sections.length === 0}
          >
            {sections.length === 0 ? (
              <option value="">
                {sectionsQuery.isLoading ? 'Loading classes...' : 'No class sections'}
              </option>
            ) : null}
            {sections.map((section) => (
              <option key={section.id} value={section.id}>
                {sectionNames.get(section.id) ?? section.name}
              </option>
            ))}
          </Select>
          <div className="flex items-center gap-2">
            <label
              htmlFor="timetable-class-date"
              className="text-sm text-muted-foreground"
            >
              Date
            </label>
            <Input
              id="timetable-class-date"
              type="date"
              value={date}
              onChange={(event) => {
                if (event.target.value) {
                  setDate(event.target.value)
                }
              }}
              className="w-40"
            />
          </div>
        </div>

        {!sectionsQuery.isLoading && sections.length === 0 ? (
          <Alert>
            <AlertDescription>
              Add a class section in Academics before you manage the timetable.
            </AlertDescription>
          </Alert>
        ) : null}

        {canManage &&
        selectedSection &&
        assignments.length === 0 &&
        !assignmentsQuery.isLoading ? (
          <Alert>
            <AlertDescription>
              This class has no subject assignments for {year.name}. Add them in the
              Subject assignments tab before you add lessons.
            </AlertDescription>
          </Alert>
        ) : null}

        <div>
          {gridQuery.error ? (
            <Alert variant="destructive" className="mb-3">
              <AlertDescription>{getErrorMessage(gridQuery.error)}</AlertDescription>
            </Alert>
          ) : null}
          <TimetableGrid
            entries={(gridQuery.data ?? []) as TimetableSlotView[]}
            mode="class"
            emptyMessage={
              gridQuery.isLoading
                ? 'Loading timetable...'
                : 'No lessons for this class on this date.'
            }
          />
        </div>

        {canManage ? (
          <div className="space-y-2 pt-2">
            <h3 className="text-sm font-medium">All lessons for this class</h3>
            <SearchForm
              value={searchInput}
              onChange={setSearchInput}
              onSubmit={() => {
                setSearch(searchInput.trim())
                setPage(1)
              }}
              placeholder="Search by subject or teacher"
              ariaLabel="Search timetable lessons"
            />
            <DataTable
              columns={columns}
              rows={slots}
              getRowId={(slot) => slot.id}
              isLoading={slotsQuery.isLoading || assignmentsQuery.isLoading}
              error={slotsQuery.error ? getErrorMessage(slotsQuery.error) : null}
              emptyMessage="No lessons match these filters."
              page={page}
              pageCount={pageCount}
              onPageChange={setPage}
            />
            <p className="text-xs text-muted-foreground">
              Started lessons cannot be deleted. Set an end date in Edit lesson to end
              them. Past lessons stay as history.
            </p>
          </div>
        ) : null}
      </CardContent>

      {dialog && selectedSection ? (
        <SlotDialog
          key={dialog.mode === 'edit' ? dialog.slot.id : 'new'}
          slot={dialog.mode === 'edit' ? dialog.slot : undefined}
          assignments={assignments}
          subjects={subjects}
          staff={staff}
          rooms={rooms}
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
        title="Delete lesson"
        description={
          deleteTarget
            ? `Delete the ${DAY_NAMES[deleteTarget.day_of_week - 1] ?? ''} lesson from ${formatTime(deleteTarget.start_time)} to ${formatTime(deleteTarget.end_time)}? This cannot be undone.`
            : ''
        }
        confirmLabel="Delete"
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
